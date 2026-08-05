import sys
import yt_dlp
import os
from pathlib import Path

def baixar_youtube(url, formato="mp3", pasta_destino="Downloads"):

    formato = formato.lower().strip().lstrip('.')
    if formato not in ("mp3", "mp4"):
        print(f"Formato inválido: {formato!r}. Use 'mp3' ou 'mp4'.")
        return

    Path(pasta_destino).mkdir(exist_ok=True)

    ydl_opts = {
        'outtmpl': os.path.join(pasta_destino, '%(title)s.%(ext)s'),
        'noplaylist': True,  
    }

    if formato == "mp3":
        ydl_opts.update({
            'format': 'bestaudio/best',  
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',  
            }],
        })
    else:
        ydl_opts.update({
            'format': 'bestvideo+bestaudio/best',  
            'merge_output_format': 'mp4',  
        })

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            titulo = info.get('title', 'Vídeo')
            duracao = info.get('duration', 0)

            print(f"Título: {titulo}")
            print(f"Duração: {duracao // 60}:{duracao % 60:02d}")
            print(f"Formato: {formato.upper()}")
            print("Iniciando download...")

            ydl.download([url])

            print(f"✓ Download concluído! Arquivo salvo em: {pasta_destino}")

    except Exception as e:
        print(f"Erro ao baixar: {str(e)}")


def escolher_formato():
    opcoes = {'1': 'mp3', 'mp3': 'mp3', '2': 'mp4', 'mp4': 'mp4'}
    while True:
        print("\nEscolha o formato:")
        print("  [1] MP3 (somente áudio)")
        print("  [2] MP4 (vídeo)")
        escolha = input("Opção (1/2) [1]: ").strip().lower()
        if escolha == "":
            return "mp3"  # padrão
        if escolha in opcoes:
            return opcoes[escolha]
        print("Opção inválida, tente novamente.")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        url_video = sys.argv[1]
        formato_escolhido = sys.argv[2] if len(sys.argv) > 2 else "mp3"
    else:
        url_video = input("Digite a URL do vídeo do YouTube: ").strip()
        formato_escolhido = escolher_formato()

    baixar_youtube(url_video, formato_escolhido)
