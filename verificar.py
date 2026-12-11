"""Checagem do que o programa precisa antes de abrir a interface.

Usa só a biblioteca padrão do Python, para funcionar mesmo sem o yt-dlp instalado.
(O próprio Python e o Tkinter são checados antes, pelo iniciar.ps1.)
"""
import importlib
import importlib.util
import shutil
import subprocess
import sys
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import ttk

SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PACOTE_PIP = "yt-dlp[default]"


@dataclass
class Item:
    nome: str
    ok: bool
    obrigatorio: bool  # se faltar, o programa não abre
    para_que: str
    como_instalar: str = ""  # comando para o usuário rodar
    via_pip: bool = False  # dá para instalar automaticamente pelo pip


def _tem_modulo(nome):
    importlib.invalidate_caches()
    return importlib.util.find_spec(nome) is not None


def verificar():
    tem_js = bool(shutil.which("deno") or shutil.which("node"))
    tem_ffmpeg = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
    return [
        Item("yt-dlp", _tem_modulo("yt_dlp"), True,
             "a biblioteca que faz os downloads",
             f'python -m pip install -U "{PACOTE_PIP}"', via_pip=True),
        Item("yt-dlp-ejs", _tem_modulo("yt_dlp_ejs"), False,
             "resolve os desafios do YouTube (sem ele dá erro 403)",
             f'python -m pip install -U "{PACOTE_PIP}"', via_pip=True),
        Item("FFmpeg", tem_ffmpeg, False,
             "converte para MP3 e junta vídeo + áudio no MP4",
             "winget install Gyan.FFmpeg"),
        Item("Node.js ou Deno", tem_js, False,
             "roda o JavaScript que o YouTube exige (sem ele dá erro 403)",
             "winget install OpenJS.NodeJS.LTS"),
    ]


def python_console():
    """O pip roda melhor com python.exe do que com pythonw.exe (sem console)."""
    p = Path(sys.executable)
    if p.name.lower() == "pythonw.exe" and (p.parent / "python.exe").exists():
        return p.parent / "python.exe"
    return p


def instalar_pacotes_python():
    """Instala/atualiza o yt-dlp com os extras. Retorna (ok, mensagem)."""
    try:
        r = subprocess.run(
            [str(python_console()), "-m", "pip", "install", "-U", PACOTE_PIP],
            capture_output=True, text=True, creationflags=SEM_JANELA, timeout=600,
        )
    except Exception as e:
        return False, str(e)
    if r.returncode != 0:
        return False, (r.stderr or r.stdout).strip()[-1500:]
    return True, ""


def versao_ytdlp():
    r = subprocess.run(
        [str(python_console()), "-m", "yt_dlp", "--version"],
        capture_output=True, text=True, creationflags=SEM_JANELA, timeout=60,
    )
    return r.stdout.strip()


class TelaVerificacao(tk.Tk):
    """Mostra o que está faltando e oferece instalar o que der."""

    def __init__(self):
        super().__init__()
        self.title("Baixar do YouTube — verificação")
        self.resizable(False, False)
        self.continuar = False
        self.instalando = False
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self._montar()

    def _montar(self):
        for w in self.winfo_children():
            w.destroy()
        itens = verificar()
        self.itens = itens

        quadro = ttk.Frame(self, padding=14)
        quadro.pack(fill="both", expand=True)
        ttk.Label(quadro, text="Algumas coisas que o programa precisa não foram encontradas:",
                  font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 10))

        for item in itens:
            linha = ttk.Frame(quadro)
            linha.pack(fill="x", pady=3)
            simbolo, cor = ("✓", "#1a7f37") if item.ok else ("✗", "#cf222e")
            tk.Label(linha, text=simbolo, fg=cor, font=("Segoe UI", 11, "bold"), width=2).pack(side="left", anchor="n")
            texto = ttk.Frame(linha)
            texto.pack(side="left", fill="x", expand=True)
            sufixo = "" if item.ok else ("  (obrigatório)" if item.obrigatorio else "  (recomendado)")
            ttk.Label(texto, text=item.nome + sufixo, font=("Segoe UI", 9, "bold")).pack(anchor="w")
            ttk.Label(texto, text=item.para_que, foreground="#555").pack(anchor="w")
            if not item.ok:
                cmd = ttk.Frame(texto)
                cmd.pack(anchor="w", pady=(2, 0))
                campo = ttk.Entry(cmd, width=48)
                campo.insert(0, item.como_instalar)
                campo.state(["readonly"])
                campo.pack(side="left")
                ttk.Button(cmd, text="Copiar", width=8,
                           command=lambda c=item.como_instalar: self._copiar(c)).pack(side="left", padx=4)

        ttk.Label(quadro, foreground="#555", wraplength=460, justify="left",
                  text="Os comandos com winget instalam programas do Windows: rode no PowerShell "
                       "e depois feche e abra este programa de novo.").pack(anchor="w", pady=(10, 0))

        self.var_status = tk.StringVar()
        ttk.Label(quadro, textvariable=self.var_status).pack(anchor="w", pady=(6, 0))

        botoes = ttk.Frame(quadro)
        botoes.pack(fill="x", pady=(10, 0))
        falta_pip = any(not i.ok and i.via_pip for i in itens)
        falta_obrigatorio = any(not i.ok and i.obrigatorio for i in itens)
        if falta_pip:
            self.botao_pip = ttk.Button(botoes, text="Instalar bibliotecas Python", command=self._instalar_pip)
            self.botao_pip.pack(side="left")
        ttk.Button(botoes, text="Sair", command=self.destroy).pack(side="right")
        abrir = ttk.Button(botoes, text="Abrir mesmo assim", command=self._abrir)
        abrir.pack(side="right", padx=6)
        if falta_obrigatorio:
            abrir.state(["disabled"])
        ttk.Button(botoes, text="Verificar de novo", command=self._reverificar).pack(side="right")

    def _copiar(self, texto):
        self.clipboard_clear()
        self.clipboard_append(texto)
        self.var_status.set("Comando copiado.")

    def _abrir(self):
        self.continuar = True
        self.destroy()

    def _reverificar(self):
        if self.instalando:
            return
        self._montar()
        if all(i.ok for i in self.itens):
            self._abrir()

    def _instalar_pip(self):
        import threading

        self.instalando = True
        self.botao_pip.state(["disabled"])
        self.var_status.set("Instalando bibliotecas Python, aguarde...")
        resultado = {}

        def trabalho():
            resultado["r"] = instalar_pacotes_python()

        t = threading.Thread(target=trabalho, daemon=True)
        t.start()

        def esperar():
            if t.is_alive():
                self.after(200, esperar)
                return
            self.instalando = False
            ok, msg = resultado["r"]
            if ok:
                self._reverificar()
            else:
                from tkinter import messagebox
                self.botao_pip.state(["!disabled"])
                self.var_status.set("Não foi possível instalar.")
                messagebox.showerror("Erro ao instalar", msg, parent=self)

        esperar()


def checar_antes_de_abrir():
    """True se pode abrir a interface. Só mostra a tela se faltar algo."""
    if all(i.ok for i in verificar()):
        return True
    tela = TelaVerificacao()
    tela.mainloop()
    return tela.continuar


if __name__ == "__main__":
    for i in verificar():
        print(("OK   " if i.ok else "FALTA") + f"  {i.nome}")
