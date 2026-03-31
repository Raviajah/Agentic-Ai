import json
import re
import urllib.parse
import requests
from flask import Flask, request, jsonify, render_template_string

# 🚨 PASTIKAN MENGGUNAKAN API KEY YANG AMAN
API_KEY = "AIzaSyCsVXX_dtFsT0pluZLDTWvfWyBTunUiJZ8"

app = Flask(__name__)
chat_history = []

class DeepLinker:
    # 1. JALUR HTTPS (Prioritas Utama - Kebal PlayStore Redirect)
    APP_LINKS = {
        "whatsapp": "https://api.whatsapp.com/send?text=",
        "telegram": "tg://",
        "discord": "https://discord.com/channels/@me",
        "instagram": "https://www.instagram.com/",
        "youtube": "https://www.youtube.com/",
        "tiktok": "https://www.tiktok.com/",
        "facebook": "https://www.facebook.com/",
        "twitter": "https://x.com/",
        "x": "https://x.com/",
        "shopee": "https://shopee.co.id/",
        "tokopedia": "https://www.tokopedia.com/",
        # SOLUSI: TradingView dan platform berita dipindah ke jalur HTTPS
        "trading view": "https://id.tradingview.com/",
        "tradingview": "https://id.tradingview.com/",
        "cnbc indonesia": "https://www.cnbcindonesia.com/",
        "cnbc": "https://www.cnbcindonesia.com/",
        "investing": "https://www.investing.com/"
    }

    # 2. JALUR PACKAGE INTENT (Solusi Universal Aplikasi Spesifik)
    PACKAGES = {
        "capcut": "com.lemon.lvoverseas",
        "cryptowave media": "com.cryptowave", 
        "cryptowave": "com.cryptowave",
        "gojek": "com.gojek.app",
        "grab": "com.grabtaxi.passenger"
    }

    @classmethod
    def get_url(cls, action, param):
        action = action.lower()
        param_clean = param.strip()
        param_q = urllib.parse.quote(param_clean)

        if action == "buka_aplikasi":
            app_name = param_clean.lower()
            
            # Cek di Jalur HTTPS
            if app_name in cls.APP_LINKS:
                return cls.APP_LINKS[app_name]
                
            # Cek di Jalur Package
            if app_name in cls.PACKAGES:
                pkg = cls.PACKAGES[app_name]
                # SOLUSI UNIVERSAL: Intent murni, tanpa paksaan action.MAIN
                return f"intent://#Intent;package={pkg};end"
                
            return None
            
        elif action == "putar_youtube":
            return f"https://www.youtube.com/results?search_query={param_q}"
            
        elif action == "putar_spotify":
            return f"https://open.spotify.com/search/{param_q}"
            
        elif action == "cari_rute":
            return f"https://www.google.com/maps/search/?api=1&query={param_q}"
            
        elif action == "kirim_wa":
            num = re.sub(r'\D', '', param.split("|")[0]) if "|" in param else ""
            msg = urllib.parse.quote(param.split("|")[1].strip()) if "|" in param else param_q
            if num.startswith("0"): num = "62" + num[1:]
            return f"https://api.whatsapp.com/send?phone={num}&text={msg}" if num else f"https://api.whatsapp.com/send?text={msg}"
            
        elif action == "cari_web":
            return f"https://www.google.com/search?q={param_q}"
            
        return None

def tanya_ai(pesan):
    global chat_history
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={API_KEY}"
    
    sys_prompt = '''Kamu adalah AI asisten pengeksekusi di Android. Ubah permintaan ke JSON murni.
{"action": "buka_aplikasi" | "putar_youtube" | "putar_spotify" | "cari_rute" | "kirim_wa" | "cari_web" | "chat_biasa", "param": "nilai_parameter", "reply": "Pesan dari AI"}

ATURAN LOGIKA KETAT:
1. "putar_spotify": param HANYA NAMA LAGU/ARTIS.
2. "putar_youtube": param HANYA NAMA LAGU/ARTIS/VIDEO.
3. "buka_aplikasi": param HANYA NAMA APLIKASI (contoh: "trading view", "capcut", "cnbc indonesia", "investing").'''

    temp_history = chat_history.copy()
    temp_history.append({"role": "user", "parts": [{"text": pesan}]})
    if len(temp_history) > 6: temp_history = temp_history[-6:]
    
    payload = {
        "systemInstruction": {"parts": [{"text": sys_prompt}]},
        "contents": temp_history,
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json"
        }
    }

    try:
        res = requests.post(url, json=payload, timeout=15, verify=False)
        res.raise_for_status()
        data = res.json()
        
        raw_text = data['candidates'][0]['content']['parts'][0]['text']
        clean_text = re.sub(r'```json\n|\n```|```', '', raw_text).strip()
        keputusan = json.loads(clean_text)
        
        chat_history.append({"role": "user", "parts": [{"text": pesan}]})
        chat_history.append({"role": "model", "parts": [{"text": clean_text}]})
        return keputusan
        
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 429:
            return {"action": "error", "reply": "⏳ Anda terlalu cepat mengirim perintah (Rate Limit). Tunggu 1 menit ya."}
        return {"action": "error", "reply": f"Gangguan API (Kode {e.response.status_code})."}
    except Exception as e:
        return {"action": "error", "reply": f"⚙️ Kesalahan internal: {str(e)}"}

@app.route('/api/chat', methods=['POST'])
def chat_endpoint():
    user_input = request.json.get("message", "")
    keputusan = tanya_ai(user_input)
    
    action = keputusan.get("action", "chat_biasa")
    param = keputusan.get("param", "")
    reply = keputusan.get("reply", "Memproses...")
    
    if action == "buka_aplikasi":
        is_valid = (param.lower() in DeepLinker.APP_LINKS) or (param.lower() in DeepLinker.PACKAGES)
        if not is_valid:
            return jsonify({
                "reply": f"Aplikasi '{param}' belum terdaftar. Silakan tambahkan URL/Package-nya di kode Agent.",
                "redirect_url": None
            })
            
    redirect_url = DeepLinker.get_url(action, param) if action not in ["chat_biasa", "error"] else None
    
    return jsonify({"reply": reply, "redirect_url": redirect_url})

@app.route('/')
def home():
    return render_template_string('''
    <!DOCTYPE html>
    <html lang="id">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <title>MiniClaw V14 - Universal Linker</title>
        <style>
            @import url('[https://fonts.googleapis.com/css2?family=Inter:wght@400;600&display=swap](https://fonts.googleapis.com/css2?family=Inter:wght@400;600&display=swap)');
            * { box-sizing: border-box; font-family: 'Inter', sans-serif; }
            body { background: #0f172a; color: #f8fafc; display: flex; flex-direction: column; height: 100vh; margin: 0; }
            #header { background: #1e293b; padding: 15px; text-align: center; font-weight: 600; font-size: 1.1rem; border-bottom: 1px solid #334155; box-shadow: 0 4px 6px rgba(0,0,0,0.1); z-index: 10; }
            #chat-container { flex: 1; overflow-y: auto; padding: 20px; display: flex; flex-direction: column; gap: 12px; scroll-behavior: smooth; }
            .msg { padding: 12px 16px; border-radius: 14px; max-width: 85%; line-height: 1.5; font-size: 15px; animation: slideUp 0.3s ease; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
            .bot { background: #3b82f6; align-self: flex-start; border-bottom-left-radius: 4px; }
            .user { background: #334155; align-self: flex-end; border-bottom-right-radius: 4px; }
            .action-btn { background: #10b981; margin-top: 8px; font-weight: 600; text-align: center; cursor: pointer; transition: 0.2s; }
            .action-btn:active { transform: scale(0.98); }
            .action-btn a { color: white; text-decoration: none; display: block; width: 100%; }
            
            #quick-actions { display: flex; gap: 10px; padding: 10px 15px; background: #1e293b; overflow-x: auto; border-top: 1px solid #334155; scrollbar-width: none; }
            #quick-actions::-webkit-scrollbar { display: none; }
            .chip { background: #475569; color: white; padding: 8px 14px; border-radius: 20px; font-size: 13px; white-space: nowrap; cursor: pointer; border: none; font-weight: 600; transition: background 0.2s; }
            .chip:active { background: #3b82f6; }
            
            #input-area { padding: 15px; background: #1e293b; display: flex; gap: 10px; }
            input { flex: 1; padding: 14px 18px; background: #0f172a; color: white; border: 1px solid #475569; border-radius: 30px; outline: none; transition: border 0.3s; font-size: 15px; }
            input:focus { border-color: #3b82f6; }
            #send-btn { padding: 10px 24px; background: #3b82f6; color: white; border: none; border-radius: 30px; font-weight: 600; cursor: pointer; transition: 0.2s; }
            #send-btn:disabled { opacity: 0.6; }
            
            .typing { display: none; align-self: flex-start; background: transparent; padding: 0; box-shadow: none; margin-left: 5px; }
            .dot { display: inline-block; width: 6px; height: 6px; background: #94a3b8; border-radius: 50%; margin: 0 2px; animation: bounce 1.3s linear infinite; }
            .dot:nth-child(2) { animation-delay: -1.1s; }
            .dot:nth-child(3) { animation-delay: -0.9s; }
            
            @keyframes slideUp { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
            @keyframes bounce { 0%, 60%, 100% { transform: translateY(0); } 30% { transform: translateY(-4px); } }
        </style>
    </head>
    <body>
        <div id="header">🤖 MiniClaw Agent V14</div>
        
        <div id="chat-container">
            <div class="msg bot">V14 Aktif! Format Intent Universal dan HTTPS Bypass telah diterapkan. PlayStore Redirect berhasil dieliminasi.</div>
            <div id="typing-indicator" class="typing"><span class="dot"></span><span class="dot"></span><span class="dot"></span></div>
        </div>

        <div id="quick-actions">
            <button class="chip" onclick="quickSend('buka trading view')">📈 TradingView</button>
            <button class="chip" onclick="quickSend('buka cnbc indonesia')">📰 CNBC</button>
            <button class="chip" onclick="quickSend('buka capcut')">✂️ CapCut</button>
            <button class="chip" onclick="quickSend('putar lagu the beatles di spotify')">🎧 Spotify</button>
        </div>

        <div id="input-area">
            <input type="text" id="text" autocomplete="off" placeholder="Ketik perintah..." onkeypress="if(event.key === 'Enter') send()">
            <button id="send-btn" onclick="send()">Kirim</button>
        </div>

        <script>
            function quickSend(text) {
                document.getElementById('text').value = text;
                send();
            }

            async function send() {
                const inp = document.getElementById('text');
                const box = document.getElementById('chat-container');
                const btn = document.getElementById('send-btn');
                const typing = document.getElementById('typing-indicator');
                
                const val = inp.value.trim(); 
                if(!val) return;
                
                box.appendChild(typing);
                box.innerHTML += `<div class="msg user">${val}</div>`;
                inp.value = '';
                btn.disabled = true;
                typing.style.display = 'block';
                box.scrollTop = box.scrollHeight;
                
                try {
                    const res = await fetch('/api/chat', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({message: val})
                    });
                    const data = await res.json();
                    
                    typing.style.display = 'none';
                    box.innerHTML += `<div class="msg bot">${data.reply}</div>`;
                    
                    if (data.redirect_url) {
                        box.innerHTML += `<div class="msg bot action-btn">
                            <a href="${data.redirect_url}" target="_top">🚀 Buka Otomatis (Klik Jika Gagal)</a>
                        </div>`;
                        
                        setTimeout(() => {
                            window.location.href = data.redirect_url;
                        }, 800);
                    }
                } catch (error) {
                    typing.style.display = 'none';
                    box.innerHTML += `<div class="msg bot" style="background:#dc2626;">Koneksi terputus.</div>`;
                } finally {
                    btn.disabled = false;
                    box.appendChild(typing);
                    box.scrollTop = box.scrollHeight;
                }
            }
        </script>
    </body>
    </html>
    ''')

if __name__ == "__main__":
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    app.run(host="0.0.0.0", port=8000, debug=False)