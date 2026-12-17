"use strict";

/*
 * وسيط واتساب ويب لنظام المدارس الذكي.
 *
 * • يرتبط بواتساب كمتصفح/جهاز مرتبط، فيولّد رمز QR حقيقياً من سيرفرات واتساب.
 * • يُمسح الرمز من: واتساب في الجوال ← الإعدادات ← الأجهزة المرتبطة ← ربط جهاز.
 * • الجلسة تُحفظ في مجلد data/ فتبقى تعمل بعد إعادة التشغيل.
 *
 * نقاط الاتصال (JSON):
 *   GET  /status  → { online, connected, linked, qr, user, error, uptimeSeconds }
 *   GET  /receipts → { ok, receipts: [...] }  (تأكيدات التسليم)
 *   POST /send    ← { to: "967771234567", text: "..." }
 *   POST /logout  → مسح الجلسة والبدء من جديد
 *
 * ملاحظة: Baileys 7 يعرّف أرقام الهواتف بـ LID تلقائياً، لذلك نرسل إلى
 * المعرّف الذي يعيده onWhatsApp بدل تركيب المعرّف يدوياً.
 */

import fs from "fs";
import http from "http";
import path from "path";
import { fileURLToPath } from "url";
import { webcrypto } from "crypto";

import QRCode from "qrcode";

// Node 18 لا يعرّف globalThis.crypto افتراضياً، وBaileys 7 يحتاجه فور تحميله.
if (!globalThis.crypto) globalThis.crypto = webcrypto;

const {
    default: makeWASocket,
    useMultiFileAuthState,
    fetchLatestBaileysVersion,
    DisconnectReason,
    Browsers
} = await import("@whiskeysockets/baileys");

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PORT = Number(process.env.WA_BRIDGE_PORT || 3100);
const HOST = process.env.WA_BRIDGE_HOST || "127.0.0.1";
const DATA_DIR = path.resolve(HERE, process.env.WA_BRIDGE_DATA || "data");
const STARTED_AT = Date.now();

const logger = {
    level: "silent",
    child() { return logger; },
    trace() {}, debug() {}, info() {}, warn() {}, error() {}, fatal() {}
};

const state = {
    connected: false,
    qr: "",
    qrText: "",
    user: "",
    error: "",
    retries: 0
};

let sock = null;
let starting = false;

// ── تأكيدات التسليم ─────────────────────────────────────────────────────────
const receipts = new Map();
const RECEIPT_LIMIT = 1200;
const RECEIPT_FILE = path.join(DATA_DIR, "receipts.json");
const ACK_STATUS = {
    0: "failed", 1: "pending", 2: "sent", 3: "delivered", 4: "read", 5: "read",
    ERROR: "failed", PENDING: "pending", SERVER_ACK: "sent",
    DELIVERY_ACK: "delivered", READ: "read", PLAYED: "read"
};
const ACK_RANK = { failed: 0, pending: 1, sent: 2, delivered: 3, read: 4 };
let saveTimer = null;

// ── نسخة من الرسائل المرسلة ─────────────────────────────────────────────────
// بعض الأجهزة تطلب «إعادة إرسال» رسالة لم تستطع فك تشفيرها. نحتفظ بالرسائل
// حتى نستطيع الرد على الطلب بدل بقائها بلا إقرار إلى الأبد.
const sentStore = new Map();
const SENT_LIMIT = 400;

function remember(map, limit, key, value) {
    map.set(key, value);
    while (map.size > limit) {
        const first = map.keys().next();
        if (first.done) break;
        map.delete(first.value);
    }
}

function rememberSent(message) {
    const id = message && message.key && message.key.id;
    if (!id) return;
    remember(sentStore, SENT_LIMIT, String(id), message);
}

async function serveRetry(key) {
    const id = String((key && key.id) || "");
    const message = id ? sentStore.get(id) : null;
    if (message) {
        state.retries += 1;
        console.log("[whatsapp-bridge] retry served", id);
        return message;
    }
    console.log("[whatsapp-bridge] retry requested but message unknown", id);
    return undefined;
}

// ── تأكيدات التسليم: حفظ وتحديث ─────────────────────────────────────────────
function persistReceipts() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
        try {
            fs.mkdirSync(DATA_DIR, { recursive: true });
            fs.writeFileSync(RECEIPT_FILE, JSON.stringify(Array.from(receipts.values()).slice(-RECEIPT_LIMIT)));
        } catch (err) {
            /* لا شيء */
        }
    }, 600);
}

function loadReceipts() {
    try {
        const rows = JSON.parse(fs.readFileSync(RECEIPT_FILE, "utf8"));
        (rows || []).forEach((row) => {
            if (row && row.id) receipts.set(String(row.id), row);
        });
    } catch (err) {
        /* لا يوجد ملف بعد */
    }
}

function rememberReceipt(id, patch) {
    if (!id) return;
    const key = String(id);
    const current = receipts.get(key) || { id: key, status: "", updatedAt: "" };
    remember(receipts, RECEIPT_LIMIT, key,
        Object.assign({}, current, patch, { updatedAt: new Date().toISOString() }));
    persistReceipts();
}

function applyStatus(id, status) {
    if (!id || !status) return;
    const current = receipts.get(String(id)) || {};
    if ((ACK_RANK[status] || 0) >= (ACK_RANK[current.status] || 0)) {
        rememberReceipt(id, { status });
    }
}

async function setQr(text) {
    state.qrText = text || "";
    if (!text) {
        state.qr = "";
        return;
    }
    try {
        state.qr = await QRCode.toDataURL(text, { margin: 1, width: 340 });
    } catch (err) {
        state.qr = "";
        state.error = "تعذر توليد صورة الرمز: " + String((err && err.message) || err);
    }
}

function clearSessionFiles() {
    try {
        fs.rmSync(DATA_DIR, { recursive: true, force: true });
    } catch (err) {
        /* لا شيء */
    }
}

// ── الاتصال بواتساب ─────────────────────────────────────────────────────────
async function start() {
    if (starting) return;
    starting = true;
    try {
        fs.mkdirSync(DATA_DIR, { recursive: true });
        const { state: auth, saveCreds } = await useMultiFileAuthState(DATA_DIR);

        let version;
        try {
            ({ version } = await fetchLatestBaileysVersion());
        } catch (err) {
            version = undefined;
        }

        sock = makeWASocket({
            auth,
            version,
            logger,
            syncFullHistory: false,
            markOnlineOnConnect: false,
            browser: Browsers.ubuntu("Chrome"),
            getMessage: (key) => serveRetry(key)
        });

        sock.ev.on("creds.update", saveCreds);

        sock.ev.on("message-receipt.update", (updates) => {
            (updates || []).forEach((item) => {
                const key = item && item.key;
                const receipt = (item && item.receipt) || {};
                if (!key || !key.id) return;
                applyStatus(key.id, receipt.readTimestamp ? "read" : "delivered");
            });
        });

        sock.ev.on("messages.update", (updates) => {
            (updates || []).forEach((item) => {
                const key = item && item.key;
                const update = (item && item.update) || {};
                if (!key || !key.id) return;
                if (update.status !== undefined && update.status !== null) {
                    applyStatus(key.id, ACK_STATUS[update.status] || "");
                }
                const params = update.messageStubParameters || [];
                if (params.length) {
                    // لا تُحوّل «تم التسليم/قُرئت» إلى فشل بسبب تحديث متأخر
                    const current = receipts.get(String(key.id)) || {};
                    if ((ACK_RANK[current.status] || 0) < ACK_RANK.sent) {
                        rememberReceipt(key.id, { status: "failed", error: String(params[0]) });
                    }
                }
            });
        });

        sock.ev.on("connection.update", (update) => {
            const connection = update && update.connection;
            const qr = update && update.qr;
            const last = update && update.lastDisconnect;

            if (qr) {
                state.error = "";
                setQr(qr);
            }

            if (connection === "open") {
                const raw = (sock.user && (sock.user.id || sock.user.jid)) || "";
                state.user = String(raw).split("@")[0].split(":")[0];
                state.connected = true;
                state.error = "";
                setQr("");
                console.log("[whatsapp-bridge] connected as", state.user);
            }

            if (connection === "close") {
                state.connected = false;
                const code = last && last.error && last.error.output ? last.error.output.statusCode : 0;
                if (code === DisconnectReason.loggedOut) {
                    state.error = "أُلغي الربط من الهاتف؛ امسح رمزاً جديداً.";
                    setQr("");
                    console.log("[whatsapp-bridge] logged out from phone");
                } else {
                    console.log("[whatsapp-bridge] connection closed, reconnecting…", code);
                    sock = null;
                    starting = false;
                    setTimeout(start, 4000);
                }
            }
        });
    } catch (err) {
        state.error = String((err && err.message) || err);
        console.error("[whatsapp-bridge] start failed", err);
        sock = null;
        setTimeout(() => { starting = false; start(); }, 8000);
        return;
    }
    starting = false;
}

// ── الإرسال ─────────────────────────────────────────────────────────────────
function normalizeJid(raw) {
    let digits = String(raw || "").replace(/\D+/g, "");
    if (digits.startsWith("00")) digits = digits.slice(2);
    if (!digits) return "";
    return digits + "@s.whatsapp.net";
}

// يشرح سبب رفض واتساب برسالة واضحة بدل النص الخام bad-request
function describeSendError(err, jid) {
    const status = (err && err.output && err.output.statusCode) || (err && err.statusCode) || 0;
    const text = String((err && err.message) || err);
    const number = String(jid || "").split("@")[0];
    if (status === 400 || text === "bad-request") {
        return "رفض واتساب الطلب (400 bad-request) للرقم " + number +
            " — تأكد أن الرقم صحيح ومسجل في واتساب، وإن تكرر فأعد ربط الجوال";
    }
    if (status === 401 || status === 403) {
        return "رفض واتساب الجلسة (" + status + ")؛ أعد ربط الجوال بمسح رمز جديد";
    }
    return text || "فشل إرسال الرسالة";
}

async function sendText(to, text, options) {
    if (!state.connected || !sock) {
        throw new Error("واتساب غير مربوط؛ امسح رمز الربط أولاً");
    }
    const jid = normalizeJid(to);
    if (!jid) throw new Error("رقم المستلم غير صحيح");
    const body = String(text || "").trim();
    if (!body) throw new Error("نص الرسالة فارغ");

    // تحديث مفتاح جهاز المستلم عند طلب إعادة الإرسال
    if (options && options.refresh) {
        try {
            await sock.assertSessions([jid], true);
            console.log("[whatsapp-bridge] session refreshed", jid);
        } catch (err) {
            /* لا شيء */
        }
    }

    // نستخدم المعرّف الرسمي من واتساب (قد يكون LID) بدل تركيب المعرّف يدوياً
    let target = jid;
    try {
        const found = await sock.onWhatsApp(jid);
        const hit = Array.isArray(found) ? found[0] : null;
        if (hit && hit.exists === false) throw new Error("الرقم غير مسجل في واتساب");
        if (hit && hit.jid) target = hit.jid;
    } catch (err) {
        const message = String((err && err.message) || err);
        if (message.includes("غير مسجل")) throw err;
        console.log("[whatsapp-bridge] onWhatsApp failed", jid, message);
    }

    try {
        const sent = await sock.sendMessage(target, { text: body });
        const id = String((sent && sent.key && sent.key.id) || "");
        rememberSent(sent);
        rememberReceipt(id, { to: target, status: "sent" });
        return { jid: target, id };
    } catch (err) {
        console.error("[whatsapp-bridge] send failed", target, err);
        throw new Error(describeSendError(err, target));
    }
}

// ── HTTP ────────────────────────────────────────────────────────────────────
function json(res, code, payload) {
    const body = JSON.stringify(payload);
    res.writeHead(code, {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "no-store",
        "Content-Length": Buffer.byteLength(body)
    });
    res.end(body);
}

function readBody(req) {
    return new Promise((resolve, reject) => {
        let raw = "";
        req.on("data", (chunk) => {
            raw += chunk;
            if (raw.length > 200000) {
                reject(new Error("payload too large"));
                req.destroy();
            }
        });
        req.on("end", () => {
            if (!raw) return resolve({});
            try {
                resolve(JSON.parse(raw));
            } catch (err) {
                reject(new Error("invalid json"));
            }
        });
        req.on("error", reject);
    });
}

const server = http.createServer((req, res) => {
    const url = (req.url || "/").split("?")[0];

    if (req.method === "GET" && url === "/status") {
        return json(res, 200, {
            online: true,
            connected: state.connected,
            linked: state.connected,
            qr: state.qr,
            qrText: state.qrText,
            user: state.user,
            error: state.error,
            retries: state.retries,
            sentCached: sentStore.size,
            uptimeSeconds: Math.round((Date.now() - STARTED_AT) / 1000)
        });
    }

    if (req.method === "GET" && url === "/health") {
        return json(res, 200, { ok: true, connected: state.connected });
    }

    if (req.method === "GET" && url === "/receipts") {
        return json(res, 200, {
            ok: true,
            receipts: Array.from(receipts.values()).slice(-RECEIPT_LIMIT)
        });
    }

    if (req.method === "POST" && url === "/send") {
        readBody(req)
            .then((payload) =>
                sendText(payload.to, payload.text, { refresh: Boolean(payload.refresh) }).then((sent) => {
                    json(res, 200, { ok: true, to: sent.jid, id: sent.id });
                })
            )
            .catch((err) => json(res, 200, { ok: false, error: String((err && err.message) || err) }));
        return;
    }

    if (req.method === "POST" && url === "/logout") {
        try {
            if (sock) sock.logout().catch(() => {});
        } catch (err) {
            /* لا شيء */
        }
        state.connected = false;
        state.user = "";
        state.qr = "";
        state.qrText = "";
        clearSessionFiles();
        starting = false;
        setTimeout(start, 1500);
        return json(res, 200, { ok: true });
    }

    return json(res, 404, { ok: false, error: "not found" });
});

server.listen(PORT, HOST, () => {
    console.log("[whatsapp-bridge] listening on http://" + HOST + ":" + PORT);
    console.log("[whatsapp-bridge] session dir:", DATA_DIR);
    loadReceipts();
    start();
});

process.on("unhandledRejection", (err) => {
    state.error = String((err && err.message) || err);
});
