"""Interface web responsiva Kings/Queens.

Executar: python3 app.py
Abrir: http://127.0.0.1:8000
Para abrir noutro dispositivo da mesma rede Wi-Fi, usar o IP local do computador.
"""

from __future__ import annotations

import json
import uuid
import webbrowser
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from engine import generate_puzzle, validate_solution

HOST = "0.0.0.0"
PORT = 8000
GAMES = {}


HTML = r"""<!doctype html>
<html lang="pt">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#121212">
<title>Kings</title>
<style>
:root {
  color-scheme: dark;
  --ink: #f2f2f2;
  --paper: #121212;
  --cell: #1e1e1e;
  --thin: #333;
  --thick: #cfcfcf;
}
* { box-sizing: border-box; }
html, body { margin:0; min-height:100%; background:var(--paper); color:var(--ink);
  font-family: system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }
body { padding: max(14px, env(safe-area-inset-top)) 14px max(18px, env(safe-area-inset-bottom)); }
main { width:min(100%, 620px); margin:0 auto; }
header { display:flex; align-items:center; justify-content:space-between; gap:12px; margin:4px 0 14px; }
h1 { font-size:clamp(1.45rem,5vw,2rem); margin:0; letter-spacing:-.04em; }
button { font:inherit; cursor:pointer; -webkit-tap-highlight-color:transparent; touch-action:manipulation; }
.action { border:1px solid #fff; border-radius:8px; padding:9px 13px; background:#fff; color:#111; font-weight:600; }
.secondary { border:1px solid #666; border-radius:8px; padding:9px 12px; background:transparent; color:var(--ink); }
#board-shell { position:relative; width:100%; aspect-ratio:1 / 1; margin-bottom:12px; }
#board { --n:5; display:grid; grid-template-columns:repeat(var(--n),minmax(0,1fr));
  grid-template-rows:repeat(var(--n),minmax(0,1fr)); gap:0; width:100%; height:100%;
  touch-action:none; user-select:none; -webkit-user-select:none; overflow:hidden; }
#board:not(:empty) { border:2px solid var(--thick); }
.cell { width:100%; height:100%; min-width:0; min-height:0; display:flex; align-items:center;
  justify-content:center; padding:0; margin:0; border:0; outline:0; border-radius:0;
  color:#fff; background:var(--cell); touch-action:none; }
.cell:focus-visible { outline:2px solid #888; outline-offset:-3px; z-index:1; }
.cell .dot { width:27%; aspect-ratio:1; border-radius:50%; background:#fff; display:block; }
.cell .crown { width:62%; height:62%; display:flex; }
.cell .crown svg { width:100%; height:100%; display:block; }
#message { position:absolute; inset:0; display:flex; align-items:center; justify-content:center;
  text-align:center; padding:20px; color:#bbb; pointer-events:none; }
#message:empty { display:none; }
#board:not(:empty) + #message { background:rgba(18,18,18,.75); }
.actions { display:flex; gap:8px; flex-wrap:wrap; }
dialog { background:#1e1e1e; color:var(--ink); border:1px solid #444; border-radius:14px;
  padding:20px; width:min(320px, calc(100vw - 40px)); }
dialog::backdrop { background:rgba(0,0,0,.7); }
dialog h2 { margin:0 0 14px; font-size:1.15rem; }
dialog p { line-height:1.5; color:#ccc; }
dialog button { display:block; width:100%; margin-top:8px; }
/* Animação de vitória */
#victory { position:absolute; inset:0; display:none; flex-direction:column; align-items:center;
  justify-content:center; background:rgba(0,0,0,.72); pointer-events:none; overflow:hidden; }
#victory.show { display:flex; animation:fade .25s ease-out; }
#victory .big { width:38%; color:#fff; animation:pop .6s cubic-bezier(.2,1.6,.4,1) both; }
#victory .big svg { width:100%; display:block; }
#victory strong { font-size:1.8rem; animation:pop .6s .15s cubic-bezier(.2,1.6,.4,1) both; }
.spark { position:absolute; left:50%; top:45%; width:9px; height:9px; border-radius:50%;
  background:#fff; animation:burst 1.1s ease-out forwards; }
@keyframes fade { from { opacity:0; } }
@keyframes pop { from { transform:scale(0) rotate(-20deg); } }
@keyframes burst { to { transform:translate(var(--x),var(--y)) scale(.2); opacity:0; } }
</style>
</head>
<body>
<main>
<header>
  <h1>Kings</h1>
  <button class="action" id="new-game">Novo jogo</button>
</header>
<div id="board-shell">
  <div id="board" aria-label="Tabuleiro de jogo"></div>
  <div id="message" role="status" aria-live="polite"></div>
  <div id="victory" aria-live="polite"></div>
</div>
<div class="actions">
  <button class="secondary" id="clear">Limpar jogadas</button>
  <button class="secondary" id="show-rules">Regras</button>
</div>
<dialog id="difficulty-dialog">
  <h2>Escolhe a dificuldade</h2>
  <button class="secondary" data-difficulty="facil">Fácil</button>
  <button class="secondary" data-difficulty="medio">Médio</button>
  <button class="secondary" data-difficulty="dificil">Difícil</button>
  <button class="secondary" data-difficulty="extremo">Extremo</button>
</dialog>
<dialog id="rules-dialog">
  <h2>Regras</h2>
  <p>Coloca uma coroa em cada linha, coluna e região. As coroas não se podem tocar, nem na diagonal.</p>
  <p>Toca uma vez para pôr ou tirar uma bola e duas vezes para pôr uma coroa. Um toque numa coroa retira-a.
  Arrasta para marcar várias casas; se começares numa casa com bola, arrastas para apagar.</p>
  <form method="dialog"><button class="action">Fechar</button></form>
</dialog>
<script>
(() => {
  const board = document.querySelector('#board');
  const messageEl = document.querySelector('#message');
  const victoryEl = document.querySelector('#victory');
  const difficultyDialog = document.querySelector('#difficulty-dialog');
  const rulesDialog = document.querySelector('#rules-dialog');
  let size = 5, gameId = null, regions = [], difficulty = null;
  let kings = new Set(), manualDots = new Set();
  let cells = [];
  let pointer = null, lastTap = null;
  let locked = true, round = 0;
  const DOUBLE_MS = 350;
  const VICTORY_MS = 1900;
  const CROWN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 17 3.8 7.5l5 4 3.2-6 3.2 6 5-4L19 17ZM4.5 19.5h15" fill="currentColor" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  const key = (r,c) => `${r},${c}`;

  async function requestGame(level) {
    const response = await fetch('/api/new', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({difficulty:level})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Não foi possível gerar o jogo.');
    return data;
  }

  function buildBoard(data) {
    size=data.size; gameId=data.game_id; regions=data.regions;
    kings=new Set(); manualDots=new Set(); cells=[];
    pointer=null; lastTap=null; locked=false;
    board.innerHTML=''; board.style.setProperty('--n', size);
    for (let r=0;r<size;r++) {
      for (let c=0;c<size;c++) {
        const cell=document.createElement('button');
        cell.type='button'; cell.className='cell';
        cell.dataset.row=r; cell.dataset.col=c;
        cell.setAttribute('aria-label',`Linha ${r+1}, coluna ${c+1}`);
        const region=regions[r][c];
        const thick='3px solid var(--thick)', thin='1px solid var(--thin)';
        cell.style.borderTop=(r===0 || regions[r-1][c]!==region) ? thick : thin;
        cell.style.borderRight=(c===size-1 || regions[r][c+1]!==region) ? thick : thin;
        cell.style.borderBottom=(r===size-1 || regions[r+1][c]!==region) ? thick : thin;
        cell.style.borderLeft=(c===0 || regions[r][c-1]!==region) ? thick : thin;
        board.appendChild(cell); cells.push(cell);
      }
    }
    render();
  }

  function hideVictory() {
    victoryEl.classList.remove('show'); victoryEl.replaceChildren();
  }

  // `pending` permite gerar o puzzle seguinte enquanto corre a animação.
  async function newGame(pending) {
    const myRound=++round;
    locked=true; pointer=null;
    const slow=setTimeout(() => { messageEl.textContent='A gerar um novo puzzle…'; }, 200);
    try {
      const data=await (pending || requestGame(difficulty));
      if (myRound!==round) return;
      hideVictory(); messageEl.textContent='';
      buildBoard(data);
    } catch (error) {
      if (myRound!==round) return;
      hideVictory(); messageEl.textContent=error.message;
    } finally { clearTimeout(slow); }
  }

  function isAutoExcluded(r,c) {
    for (const pos of kings) {
      const [kr,kc]=pos.split(',').map(Number);
      if (r===kr || c===kc || regions[r][c]===regions[kr][kc]) return true;
      if (Math.abs(r-kr)===1 && Math.abs(c-kc)===1) return true;
    }
    return false;
  }

  function setDot(cell, erase) {
    const r=Number(cell.dataset.row), c=Number(cell.dataset.col), pos=key(r,c);
    if (kings.has(pos)) return;
    if (erase) {
      if (!manualDots.delete(pos)) return;
    } else {
      // As exclusões automáticas não mexem nas bolas marcadas à mão.
      if (manualDots.has(pos) || isAutoExcluded(r,c)) return;
      manualDots.add(pos);
    }
    render();
  }

  function toggleKing(cell) {
    const r=Number(cell.dataset.row), c=Number(cell.dataset.col), pos=key(r,c);
    if (kings.has(pos)) {
      kings.delete(pos);
      render();
      return;
    }
    // Não permitir colocar uma coroa numa célula excluída por outra coroa.
    if (isAutoExcluded(r,c)) return;
    manualDots.delete(pos);
    kings.add(pos);
    render();
    if (kings.size===size) checkSolution();
  }

  function render() {
    cells.forEach(cell => {
      const r=Number(cell.dataset.row), c=Number(cell.dataset.col), pos=key(r,c);
      cell.replaceChildren();
      if (kings.has(pos)) {
        const crown=document.createElement('span');
        crown.className='crown';
        crown.innerHTML=CROWN;
        cell.appendChild(crown);
      } else if (manualDots.has(pos) || isAutoExcluded(r,c)) {
        const dot=document.createElement('span');
        dot.className='dot'; cell.appendChild(dot);
      }
    });
  }

  // Tudo reage logo ao premir, sem esperar para ver se é um duplo toque:
  // o 1.º toque marca a bola e o 2.º transforma-a em coroa.
  board.addEventListener('pointerdown', event => {
    const cell=event.target.closest('.cell');
    if (!cell || locked || pointer) return;
    if (event.pointerType==='mouse' && event.button!==0) return;
    event.preventDefault();
    const r=Number(cell.dataset.row), c=Number(cell.dataset.col), pos=key(r,c);
    const now=performance.now();
    if (lastTap && lastTap.pos===pos && now-lastTap.time<DOUBLE_MS) {
      // Depois de retirar uma coroa, um 2.º toque por hábito é ignorado.
      if (!lastTap.removed) toggleKing(cell);
      lastTap=null;
      return;
    }
    // Um só toque retira a coroa.
    if (kings.has(pos)) {
      lastTap={pos,time:now,removed:true};
      toggleKing(cell);
      return;
    }
    lastTap={pos,time:now};
    const erase=(manualDots.has(pos) || isAutoExcluded(r,c));
    // Tocar numa bola automática não apaga a bola manual que possa estar por baixo.
    const autoDot=isAutoExcluded(r,c);
    pointer={id:event.pointerId, erase, x:event.clientX, y:event.clientY, start:cell, dragged:false};
    if (!autoDot) setDot(cell, erase);
    try { board.setPointerCapture(event.pointerId); } catch (_) {}
  });

  board.addEventListener('pointermove', event => {
    if (!pointer || event.pointerId!==pointer.id) return;
    const x=event.clientX, y=event.clientY;
    // Percorrer o trajeto todo, para um arrasto rápido não saltar casas.
    const step=board.clientWidth/size/4;
    const steps=Math.max(1, Math.ceil(Math.hypot(x-pointer.x, y-pointer.y)/step));
    for (let i=1;i<=steps;i++) {
      const element=document.elementFromPoint(
        pointer.x+(x-pointer.x)*i/steps, pointer.y+(y-pointer.y)*i/steps);
      const cell=element && element.closest('.cell');
      if (!cell || (!pointer.dragged && cell===pointer.start)) continue;
      if (!pointer.dragged) { pointer.dragged=true; lastTap=null; setDot(pointer.start, pointer.erase); }
      setDot(cell, pointer.erase);
    }
    pointer.x=x; pointer.y=y;
  });

  function endPointer(event) {
    if (pointer && event.pointerId===pointer.id) pointer=null;
  }
  board.addEventListener('pointerup',endPointer);
  board.addEventListener('pointercancel',endPointer);

  async function checkSolution() {
    const myRound=round;
    try {
      const response=await fetch('/api/check', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({game_id:gameId,kings:[...kings].map(p=>p.split(',').map(Number))})
      });
      const data=await response.json();
      if (myRound!==round) return;
      if (data.valid) celebrate();
      else messageEl.textContent=data.message;
    } catch (_) { messageEl.textContent='Não foi possível verificar a solução.'; }
  }

  function celebrate() {
    locked=true; pointer=null;
    victoryEl.innerHTML=`<div class="big">${CROWN}</div><strong>Vitória!</strong>`;
    for (let i=0;i<28;i++) {
      const spark=document.createElement('i');
      const angle=i/28*Math.PI*2, distance=130+Math.random()*170;
      spark.className='spark';
      spark.style.setProperty('--x',`${Math.cos(angle)*distance}px`);
      spark.style.setProperty('--y',`${Math.sin(angle)*distance}px`);
      victoryEl.appendChild(spark);
    }
    victoryEl.classList.add('show');
    const myRound=round;
    const next=requestGame(difficulty);
    next.catch(() => {});
    setTimeout(() => { if (myRound===round) newGame(next); }, VICTORY_MS);
  }

  document.querySelector('#new-game').addEventListener('click',() => difficultyDialog.showModal());
  difficultyDialog.addEventListener('click',event => {
    const button=event.target.closest('[data-difficulty]');
    if (button) {
      difficulty=button.dataset.difficulty;
      difficultyDialog.close();
      newGame();
    } else if (event.target===difficultyDialog && difficulty) {
      difficultyDialog.close();
    }
  });
  // Sem um primeiro jogo, não se pode fechar a escolha de dificuldade.
  difficultyDialog.addEventListener('cancel',event => { if (!difficulty) event.preventDefault(); });
  document.querySelector('#clear').addEventListener('click',() => {
    if (locked) return;
    kings.clear(); manualDots.clear(); lastTap=null; messageEl.textContent=''; render();
  });
  document.querySelector('#show-rules').addEventListener('click',() => rulesDialog.showModal());
  difficultyDialog.showModal();
})();
</script>
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, payload):
        self._send(status, json.dumps(payload, ensure_ascii=False), "application/json; charset=utf-8")

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 100_000:
            raise ValueError("Pedido demasiado grande.")
        return json.loads(self.rfile.read(length) or b"{}")

    def do_GET(self):
        if self.path not in ("/", "/index.html"):
            self._send(404, "Not found", "text/plain; charset=utf-8")
            return
        self._send(200, HTML, "text/html; charset=utf-8")

    def do_POST(self):
        try:
            payload = self._read_json()
            if self.path == "/api/new":
                difficulty = str(payload.get("difficulty", "facil"))
                size, _, regions = generate_puzzle(difficulty)
                game_id = uuid.uuid4().hex
                GAMES[game_id] = (size, regions)
                # O servidor guarda a solução/regiões apenas para validar;
                # a solução não é enviada ao browser.
                self._json(200, {
                    "game_id": game_id,
                    "size": size,
                    "regions": regions,
                })
                return

            if self.path == "/api/check":
                game_id = payload.get("game_id")
                if game_id not in GAMES:
                    self._json(400, {"message": "Este jogo já não está disponível. Cria um novo."})
                    return
                size, regions = GAMES[game_id]
                kings = [tuple(pos) for pos in payload.get("kings", [])]
                valid, message = validate_solution(kings, regions, size)
                self._json(200, {"valid": valid, "message": message})
                return

            self._json(404, {"error": "Endpoint não encontrado."})
        except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            self._json(400, {"error": str(exc), "message": str(exc)})
        except Exception as exc:
            self._json(500, {"error": f"Erro interno: {exc}", "message": "Erro interno ao processar o pedido."})

    def log_message(self, fmt, *args):
        print("[Kings/Queens] " + fmt % args)


def main():
    try:
        server = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError as exc:
        print(f"Não foi possível iniciar o servidor na porta {PORT}: {exc}")
        print("Verifica se já tens outra instância a correr.")
        return

    print(f"Aplicação disponível no computador: http://127.0.0.1:{PORT}")
    print("Para Android na mesma rede Wi-Fi, usa o IP local deste computador:")
    print("  hostname -I")
    print("Mantém este terminal aberto. Ctrl+C para terminar.")
    threading.Timer(0.8, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor terminado.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
