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


def separar_links(texto):
    """Um link por linha; ignora linhas vazias e links repetidos, mantendo a ordem."""
    return list(dict.fromkeys(linha.strip() for linha in texto.splitlines() if linha.strip()))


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
        self.geometry("720x640")
        self.minsize(560, 520)

        # Mensagens da thread de download para a interface
        self.fila = queue.Queue()
        self.baixando = False
        self.parar = threading.Event()  # pedido para interromper a sequência

        self._montar_tela()
        PASTA_DOWNLOADS.mkdir(exist_ok=True)
        self.atualizar_lista()
        self.after(100, self._processar_fila)

    # ---------- montagem da tela ----------
    def _montar_tela(self):
        pad = {"padx": 10, "pady": 6}

        self.abas = ttk.Notebook(self)
        self.abas.pack(fill="x", **pad)
        self._montar_aba_unico()
        self._montar_aba_sequencia()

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

    def _montar_aba_unico(self):
        aba = ttk.Frame(self.abas, padding=8)
        self.abas.add(aba, text="Um vídeo")

        # URL
        topo = ttk.Frame(aba)
        topo.pack(fill="x")
        ttk.Label(topo, text="URL do vídeo:").pack(side="left")
        self.var_url = tk.StringVar()
        self.campo_url = ttk.Entry(topo, textvariable=self.var_url)
        self.campo_url.pack(side="left", fill="x", expand=True, padx=(6, 6))
        self.campo_url.bind("<Return>", lambda e: self.baixar())
        ttk.Button(topo, text="Colar", command=self.colar_url).pack(side="left")

        # Formato + botão baixar
        meio = ttk.Frame(aba)
        meio.pack(fill="x", pady=(10, 0))
        self.var_formato = tk.StringVar(value="mp4")
        self._opcoes_formato(meio, self.var_formato)
        self.botao_baixar = ttk.Button(meio, text="Baixar", command=self.baixar)
        self.botao_baixar.pack(side="right")

    def _montar_aba_sequencia(self):
        aba = ttk.Frame(self.abas, padding=8)
        self.abas.add(aba, text="Vários em sequência")

        topo = ttk.Frame(aba)
        topo.pack(fill="x")
        ttk.Label(topo, text="Cole os links, um por linha:").pack(side="left")
        self.botao_limpar_links = ttk.Button(topo, text="Limpar", command=lambda: self._definir_links([]))
        self.botao_limpar_links.pack(side="right")
        self.botao_colar_links = ttk.Button(topo, text="Colar", command=self.colar_links)
        self.botao_colar_links.pack(side="right", padx=6)

        quadro = ttk.Frame(aba)
        quadro.pack(fill="x", pady=(6, 0))
        self.campo_links = tk.Text(quadro, height=7, wrap="none", undo=True, font=("Segoe UI", 9))
        rolagem = ttk.Scrollbar(quadro, orient="vertical", command=self.campo_links.yview)
        self.campo_links.configure(yscrollcommand=rolagem.set)
        rolagem.pack(side="right", fill="y")
        self.campo_links.pack(side="left", fill="x", expand=True)

        meio = ttk.Frame(aba)
        meio.pack(fill="x", pady=(10, 0))
        self.var_formato_seq = tk.StringVar(value="mp3")
        self._opcoes_formato(meio, self.var_formato_seq)
        self.botao_baixar_seq = ttk.Button(meio, text="Baixar todos", command=self.baixar_sequencia)
        self.botao_baixar_seq.pack(side="right")
        self.botao_parar = ttk.Button(meio, text="Parar", command=self.parar_sequencia)
        self.botao_parar.pack(side="right", padx=6)
        self.botao_parar.state(["disabled"])

    def _opcoes_formato(self, pai, variavel):
        ttk.Radiobutton(pai, text="Vídeo (MP4)", value="mp4", variable=variavel).pack(side="left")
        ttk.Radiobutton(pai, text="Áudio (MP3)", value="mp3", variable=variavel).pack(side="left", padx=12)

    # ---------- ações ----------
    def colar_url(self):
        try:
            self.var_url.set(self.clipboard_get().strip())
        except tk.TclError:
            pass

    def colar_links(self):
        try:
            novos = self.clipboard_get()
        except tk.TclError:
            return
        self._definir_links(separar_links(self.campo_links.get("1.0", "end") + "\n" + novos))

    def _definir_links(self, links):
        self.campo_links.delete("1.0", "end")
        self.campo_links.insert("1.0", "".join(link + "\n" for link in links))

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
        self._comecou()
        self.var_status.set("Buscando informações do vídeo...")
        formato = self.var_formato.get()
        threading.Thread(target=self._baixar_em_segundo_plano, args=(url, formato), daemon=True).start()

    def baixar_sequencia(self):
        if self.baixando:
            return
        links = separar_links(self.campo_links.get("1.0", "end"))
        if not links:
            messagebox.showwarning("Baixar", "Cole pelo menos um link, um por linha.")
            return
        self._comecou()
        self.parar.clear()
        self.botao_parar.state(["!disabled"])
        # A lista fica travada até o fim, quando sobram nela só os links que faltaram
        self.campo_links.configure(state="disabled")
        self.botao_colar_links.state(["disabled"])
        self.botao_limpar_links.state(["disabled"])
        formato = self.var_formato_seq.get()
        threading.Thread(target=self._sequencia_em_segundo_plano, args=(links, formato), daemon=True).start()

    def parar_sequencia(self):
        self.parar.set()
        self.botao_parar.state(["disabled"])
        self.var_status.set("Parando...")

    # ---------- download (roda fora da thread da interface) ----------
    def _baixar_em_segundo_plano(self, url, formato):
        try:
            self.fila.put(("fim", self._baixar_um(url, formato)))
        except Exception as e:
            self.fila.put(("erro", str(e)))

    def _sequencia_em_segundo_plano(self, links, formato):
        """Baixa um link por vez; se um falhar, anota o erro e segue para o próximo."""
        baixados, erros = 0, []
        restantes = []
        for i, url in enumerate(links):
            if self.parar.is_set():
                restantes = links[i:]
                break
            prefixo = f"[{i + 1}/{len(links)}] "
            self.fila.put(("progresso", 0))
            self.fila.put(("status", prefixo + "Buscando informações..."))
            try:
                nome = self._baixar_um(url, formato, prefixo, self.parar)
                baixados += 1
                self.fila.put(("item_ok", nome))
            except Exception as e:
                if self.parar.is_set():
                    restantes = links[i:]
                    break
                erros.append((url, str(e)))
        self.fila.put(("fim_sequencia", (baixados, erros, restantes)))

    def _baixar_um(self, url, formato, prefixo="", parar=None):
        """Baixa um link e devolve o nome do arquivo final. Lança exceção se falhar."""
        import yt_dlp
        from downloadyt import montar_opcoes

        def hook_parar(d):
            if parar is not None and parar.is_set():
                raise yt_dlp.utils.DownloadCancelled("Interrompido pelo usuário")

        logger = LoggerSilencioso()
        opcoes = montar_opcoes(formato, str(PASTA_DOWNLOADS))
        opcoes.update({
            "logger": logger,
            "noprogress": True,
            "progress_hooks": [hook_parar, self._hook_progresso],
            "postprocessor_hooks": [lambda d: self._hook_pos(d, prefixo)],
        })
        try:
            with yt_dlp.YoutubeDL(opcoes) as ydl:
                info = ydl.extract_info(url, download=False)
                hook_parar(None)
                titulo = info.get("title", "vídeo")
                self.fila.put(("status", f"{prefixo}Baixando: {titulo}"))
                ydl.download([url])
        except Exception as e:
            raise RuntimeError(logger.erros[-1] if logger.erros else str(e)) from e
        ext = "mp3" if formato == "mp3" else "mp4"
        return Path(ydl.prepare_filename(info)).with_suffix("." + ext).name

    def _hook_progresso(self, d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            if total:
                pct = d.get("downloaded_bytes", 0) * 100 / total
                self.fila.put(("progresso", pct))
        elif d["status"] == "finished":
            self.fila.put(("progresso", 100))

    def _hook_pos(self, d, prefixo=""):
        if d["status"] == "started":
            nomes = {"FFmpegExtractAudio": "Convertendo para MP3...", "Merger": "Juntando vídeo e áudio..."}
            self.fila.put(("status", prefixo + nomes.get(d.get("postprocessor"), "Finalizando...")))

    # ---------- atualizar o yt-dlp ----------
    def atualizar_ytdlp(self):
        if self.baixando:
            return
        self._comecou(esconder_update=False)  # bloqueia novos downloads durante a atualização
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
                    if not self.parar.is_set():  # não apaga o "Parando..."
                        self.var_status.set(valor)
                elif tipo == "item_ok":
                    self.atualizar_lista(selecionar=valor)
                elif tipo == "fim_sequencia":
                    self._terminou_sequencia(*valor)
                elif tipo == "fim":
                    self._terminou()
                    self.var_status.set(f"✓ Download concluído: {valor}")
                    self.var_url.set("")
                    self.atualizar_lista(selecionar=valor)
                elif tipo == "erro":
                    self._terminou()
                    self.barra["value"] = 0
                    self.var_status.set("Erro no download. Se persistir, tente atualizar o yt-dlp →")
                    self._mostrar_botao_update()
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

    def _comecou(self, esconder_update=True):
        self.baixando = True
        self.botao_baixar.state(["disabled"])
        self.botao_baixar_seq.state(["disabled"])
        self.barra["value"] = 0
        if esconder_update:
            self.botao_update.pack_forget()

    def _terminou(self):
        self.baixando = False
        self.botao_baixar.state(["!disabled"])
        self.botao_baixar_seq.state(["!disabled"])

    def _terminou_sequencia(self, baixados, erros, restantes):
        self._terminou()
        interrompido = self.parar.is_set() and bool(restantes)
        self.parar.clear()
        self.botao_parar.state(["disabled"])
        self.campo_links.configure(state="normal")
        self.botao_colar_links.state(["!disabled"])
        self.botao_limpar_links.state(["!disabled"])
        # Deixa na caixa só o que não foi baixado, para tentar de novo com um clique
        self._definir_links([url for url, _ in erros] + restantes)

        resumo = f"{baixados} baixado(s)"
        if erros:
            resumo += f", {len(erros)} com erro"
        if restantes:
            resumo += f", {len(restantes)} não baixado(s)"
        self.var_status.set(("Interrompido: " if interrompido else "✓ Sequência concluída: " if not erros
                             else "Sequência terminada: ") + resumo)
        if not baixados or interrompido:
            self.barra["value"] = 0
        self.atualizar_lista()
        if erros:
            self._mostrar_botao_update()
            detalhes = "\n\n".join(f"{url}\n{msg[:300]}" for url, msg in erros[:5])
            if len(erros) > 5:
                detalhes += f"\n\n... e mais {len(erros) - 5}."
            messagebox.showerror(
                "Alguns links falharam",
                f"{resumo}.\nOs links que falharam continuam na caixa para tentar de novo.\n\n{detalhes}",
            )

    def _mostrar_botao_update(self):
        self.botao_update.state(["!disabled"])
        self.botao_update.pack(side="left", padx=8)


if __name__ == "__main__":
    if checar_antes_de_abrir():
        App().mainloop()
