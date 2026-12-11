"""Interface gráfica para baixar vídeos/áudios do YouTube.

Rode com:  python interface.py   (ou pythonw interface.py, sem janela de console)
"""
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

from verificar import checar_antes_de_abrir, instalar_pacotes_python, versao_ytdlp

# yt_dlp e downloadyt são importados só na hora do download, para o programa
# conseguir abrir (e mostrar o que falta) mesmo sem o yt-dlp instalado.

PASTA_DOWNLOADS = Path(__file__).resolve().parent / "Downloads"


def tamanho_legivel(n):
    for unidade in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unidade}" if unidade == "B" else f"{n:.1f} {unidade}"
        n /= 1024
    return f"{n:.1f} TB"


class LoggerSilencioso:
    """Evita que o yt-dlp escreva no console; guarda só os erros."""

    def __init__(self):
        self.erros = []

    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        self.erros.append(msg)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Baixar do YouTube")
        self.geometry("720x520")
        self.minsize(560, 400)

        # Mensagens da thread de download para a interface
        self.fila = queue.Queue()
        self.baixando = False

        self._montar_tela()
        PASTA_DOWNLOADS.mkdir(exist_ok=True)
        self.atualizar_lista()
        self.after(100, self._processar_fila)

    # ---------- montagem da tela ----------
    def _montar_tela(self):
        pad = {"padx": 10, "pady": 6}

        # URL
        topo = ttk.Frame(self)
        topo.pack(fill="x", **pad)
        ttk.Label(topo, text="URL do vídeo:").pack(side="left")
        self.var_url = tk.StringVar()
        self.campo_url = ttk.Entry(topo, textvariable=self.var_url)
        self.campo_url.pack(side="left", fill="x", expand=True, padx=(6, 6))
        self.campo_url.bind("<Return>", lambda e: self.baixar())
        ttk.Button(topo, text="Colar", command=self.colar_url).pack(side="left")

        # Formato + botão baixar
        meio = ttk.Frame(self)
        meio.pack(fill="x", **pad)
        self.var_formato = tk.StringVar(value="mp4")
        ttk.Radiobutton(meio, text="Vídeo (MP4)", value="mp4", variable=self.var_formato).pack(side="left")
        ttk.Radiobutton(meio, text="Áudio (MP3)", value="mp3", variable=self.var_formato).pack(side="left", padx=12)
        self.botao_baixar = ttk.Button(meio, text="Baixar", command=self.baixar)
        self.botao_baixar.pack(side="right")

        # Progresso
        prog = ttk.Frame(self)
        prog.pack(fill="x", **pad)
        self.barra = ttk.Progressbar(prog, maximum=100)
        self.barra.pack(fill="x")
        linha_status = ttk.Frame(prog)
        linha_status.pack(fill="x", pady=(4, 0))
        self.var_status = tk.StringVar(value="Pronto.")
        ttk.Label(linha_status, textvariable=self.var_status).pack(side="left")
        # Só aparece quando um download dá erro
        self.botao_update = ttk.Button(linha_status, text="Atualizar yt-dlp", command=self.atualizar_ytdlp)

        # Lista de arquivos
        ttk.Label(self, text="Arquivos na pasta Downloads (clique duas vezes para abrir):").pack(anchor="w", padx=10)
        lista = ttk.Frame(self)
        lista.pack(fill="both", expand=True, padx=10, pady=(2, 6))
        colunas = ("tamanho", "data")
        self.tabela = ttk.Treeview(lista, columns=colunas, show="tree headings", selectmode="browse")
        self.tabela.heading("#0", text="Nome")
        self.tabela.heading("tamanho", text="Tamanho")
        self.tabela.heading("data", text="Modificado em")
        self.tabela.column("#0", width=400)
        self.tabela.column("tamanho", width=90, anchor="e", stretch=False)
        self.tabela.column("data", width=130, anchor="center", stretch=False)
        rolagem = ttk.Scrollbar(lista, orient="vertical", command=self.tabela.yview)
        self.tabela.configure(yscrollcommand=rolagem.set)
        self.tabela.pack(side="left", fill="both", expand=True)
        rolagem.pack(side="right", fill="y")
        self.tabela.bind("<Double-1>", lambda e: self.abrir_arquivo())
        self.tabela.bind("<Return>", lambda e: self.abrir_arquivo())

        # Botões de baixo
        baixo = ttk.Frame(self)
        baixo.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(baixo, text="Abrir arquivo", command=self.abrir_arquivo).pack(side="left")
        ttk.Button(baixo, text="Abrir pasta Downloads", command=self.abrir_pasta).pack(side="left", padx=6)
        ttk.Button(baixo, text="Atualizar lista", command=self.atualizar_lista).pack(side="right")

    # ---------- ações ----------
    def colar_url(self):
        try:
            self.var_url.set(self.clipboard_get().strip())
        except tk.TclError:
            pass

    def atualizar_lista(self, selecionar=None):
        self.tabela.delete(*self.tabela.get_children())
        arquivos = [p for p in PASTA_DOWNLOADS.iterdir() if p.is_file()]
        arquivos.sort(key=lambda p: p.stat().st_mtime, reverse=True)  # mais recentes primeiro
        for p in arquivos:
            st = p.stat()
            data = datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M")
            self.tabela.insert("", "end", iid=p.name, text=p.name, values=(tamanho_legivel(st.st_size), data))
        if selecionar and self.tabela.exists(selecionar):
            self.tabela.selection_set(selecionar)
            self.tabela.see(selecionar)

    def abrir_arquivo(self):
        sel = self.tabela.selection()
        if not sel:
            messagebox.showinfo("Abrir arquivo", "Selecione um arquivo na lista.")
            return
        caminho = PASTA_DOWNLOADS / sel[0]
        if not caminho.exists():
            self.atualizar_lista()
            return
        os.startfile(caminho)  # abre com o programa padrão do Windows

    def abrir_pasta(self):
        os.startfile(PASTA_DOWNLOADS)

    def baixar(self):
        if self.baixando:
            return
        url = self.var_url.get().strip()
        if not url:
            messagebox.showwarning("Baixar", "Digite ou cole a URL do vídeo.")
            return
        self.baixando = True
        self.botao_baixar.state(["disabled"])
        self.botao_update.pack_forget()
        self.barra["value"] = 0
        self.var_status.set("Buscando informações do vídeo...")
        formato = self.var_formato.get()
        threading.Thread(target=self._baixar_em_segundo_plano, args=(url, formato), daemon=True).start()

    # ---------- download (roda fora da thread da interface) ----------
    def _baixar_em_segundo_plano(self, url, formato):
        import yt_dlp
        from downloadyt import montar_opcoes

        logger = LoggerSilencioso()
        opcoes = montar_opcoes(formato, str(PASTA_DOWNLOADS))
        opcoes.update({
            "logger": logger,
            "noprogress": True,
            "progress_hooks": [self._hook_progresso],
            "postprocessor_hooks": [self._hook_pos],
        })
        try:
            with yt_dlp.YoutubeDL(opcoes) as ydl:
                info = ydl.extract_info(url, download=False)
                titulo = info.get("title", "vídeo")
                self.fila.put(("status", f"Baixando: {titulo}"))
                ydl.download([url])
            ext = "mp3" if formato == "mp3" else "mp4"
            nome_final = Path(ydl.prepare_filename(info)).with_suffix("." + ext).name
            self.fila.put(("fim", nome_final))
        except Exception as e:
            msg = logger.erros[-1] if logger.erros else str(e)
            self.fila.put(("erro", msg))

    def _hook_progresso(self, d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            if total:
                pct = d.get("downloaded_bytes", 0) * 100 / total
                self.fila.put(("progresso", pct))
        elif d["status"] == "finished":
            self.fila.put(("progresso", 100))

    def _hook_pos(self, d):
        if d["status"] == "started":
            nomes = {"FFmpegExtractAudio": "Convertendo para MP3...", "Merger": "Juntando vídeo e áudio..."}
            self.fila.put(("status", nomes.get(d.get("postprocessor"), "Finalizando...")))

    # ---------- atualizar o yt-dlp ----------
    def atualizar_ytdlp(self):
        if self.baixando:
            return
        self.baixando = True  # bloqueia novos downloads durante a atualização
        self.botao_baixar.state(["disabled"])
        self.botao_update.state(["disabled"])
        self.barra.configure(mode="indeterminate")
        self.barra.start(15)
        self.var_status.set("Atualizando o yt-dlp, aguarde...")
        threading.Thread(target=self._atualizar_em_segundo_plano, daemon=True).start()

    def _atualizar_em_segundo_plano(self):
        ok, msg = instalar_pacotes_python()
        if not ok:
            self.fila.put(("update_erro", msg))
            return
        try:
            self.fila.put(("update_ok", versao_ytdlp()))
        except Exception as e:
            self.fila.put(("update_erro", str(e)))

    def _reiniciar(self):
        # O yt-dlp antigo continua carregado na memória; é preciso abrir o programa de novo
        subprocess.Popen([sys.executable, str(Path(__file__).resolve())])
        self.destroy()

    # ---------- atualiza a tela com o que veio da thread ----------
    def _processar_fila(self):
        try:
            while True:
                tipo, valor = self.fila.get_nowait()
                if tipo == "progresso":
                    self.barra["value"] = valor
                elif tipo == "status":
                    self.var_status.set(valor)
                elif tipo == "fim":
                    self._terminou()
                    self.var_status.set(f"✓ Download concluído: {valor}")
                    self.var_url.set("")
                    self.atualizar_lista(selecionar=valor)
                elif tipo == "erro":
                    self._terminou()
                    self.barra["value"] = 0
                    self.var_status.set("Erro no download. Se persistir, tente atualizar o yt-dlp →")
                    self.botao_update.state(["!disabled"])
                    self.botao_update.pack(side="left", padx=8)
                    messagebox.showerror("Erro ao baixar", valor)
                elif tipo in ("update_ok", "update_erro"):
                    self._terminou()
                    self.barra.stop()
                    self.barra.configure(mode="determinate", value=0)
                    if tipo == "update_erro":
                        self.botao_update.state(["!disabled"])
                        self.var_status.set("Não foi possível atualizar o yt-dlp.")
                        messagebox.showerror("Erro ao atualizar", valor)
                    else:
                        self.botao_update.pack_forget()
                        self.var_status.set(f"yt-dlp atualizado (versão {valor}).")
                        if messagebox.askyesno(
                            "Atualizado",
                            f"yt-dlp atualizado para a versão {valor}.\n\n"
                            "É preciso reabrir o programa para usar a nova versão. Reabrir agora?",
                        ):
                            self._reiniciar()
                            return
        except queue.Empty:
            pass
        self.after(100, self._processar_fila)

    def _terminou(self):
        self.baixando = False
        self.botao_baixar.state(["!disabled"])


if __name__ == "__main__":
    if checar_antes_de_abrir():
        App().mainloop()
