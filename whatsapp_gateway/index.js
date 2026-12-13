const express = require('express');
const { default: makeWASocket, useMultiFileAuthState, DisconnectReason } = require('@whiskeysockets/baileys');
const pino = require('pino');
const qrcode = require('qrcode-terminal');

const app = express();
app.use(express.json());

const GATEWAY_TOKEN = process.env.GATEWAY_TOKEN || 'erp-local-secret-token';

app.use((req, res, next) => {
    const headerToken = req.headers['x-api-token'];
    const authHeader = req.headers['authorization'] || '';
    const bearerToken = authHeader.startsWith('Bearer ') ? authHeader.slice(7).trim() : '';

    if (headerToken !== GATEWAY_TOKEN && bearerToken !== GATEWAY_TOKEN) {
        return res.status(401).json({ error: 'Unauthorized: invalid or missing API token' });
    }
    next();
});

let sock = null;

async function connectToWhatsApp() {
    const { state, saveCreds } = await useMultiFileAuthState('auth_info_baileys');
    
    sock = makeWASocket({
        auth: state,
        printQRInTerminal: true,
        logger: pino({ level: 'silent' })
    });
    
    sock.ev.on('creds.update', saveCreds);
    
    sock.ev.on('connection.update', (update) => {
        const { connection, lastDisconnect, qr } = update;
        
        if (qr) {
            console.log("=== ESCANEIE O QR CODE COM O WHATSAPP ===");
            qrcode.generate(qr, {small: true});
        }
        
        if (connection === 'close') {
            const shouldReconnect = (lastDisconnect.error?.output?.statusCode !== DisconnectReason.loggedOut);
            console.log('Connection closed due to ', lastDisconnect.error, ', reconnecting ', shouldReconnect);
            if (shouldReconnect) {
                connectToWhatsApp();
            }
        } else if (connection === 'open') {
            console.log('Opened connection to WhatsApp!');
        }
    });
}

connectToWhatsApp();

app.post('/send', async (req, res) => {
    if (!sock) {
        return res.status(500).json({ error: 'WhatsApp socket not initialized' });
    }
    
    const { number, text } = req.body;
    if (!number || !text) {
        return res.status(400).json({ error: 'Missing number or text' });
    }
    
    // Baileys needs jid format: 5511999999999@s.whatsapp.net
    const jid = number + '@s.whatsapp.net';
    
    try {
        // Checking if the number is on whatsapp
        const [result] = await sock.onWhatsApp(jid);
        if (!result || !result.exists) {
            return res.status(404).json({ error: 'Number not on WhatsApp' });
        }
        
        await sock.sendMessage(jid, { text: text });
        console.log(`Message sent to ${jid}`);
        res.json({ success: true });
    } catch (err) {
        console.error('Error sending message:', err);
        res.status(500).json({ error: err.toString() });
    }
});

const HOST = '127.0.0.1';
const PORT = process.env.PORT || 3333;
app.listen(PORT, HOST, () => {
    console.log(`WhatsApp Gateway listening on http://${HOST}:${PORT}`);
});
