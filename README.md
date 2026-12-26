# Baixar do YouTube

Programa para Windows que baixa vídeos (MP4) e áudios (MP3) do YouTube, com interface gráfica. Usa o [yt-dlp](https://github.com/yt-dlp/yt-dlp).

> 🤖 **Este projeto foi gerado com IA**, incluindo o código e este README.

## O que faz

- Baixa um vídeo em MP4 ou só o áudio em MP3 (192 kbps).
- Baixa vários links em sequência: cole a lista, um link por linha.
- Se um link da lista falhar, segue para o próximo e deixa na caixa só os que faltaram.
- Lista os arquivos baixados e abre cada um com dois cliques.
- Ao abrir, avisa se falta algum requisito e mostra como instalar.

## Requisitos

- Windows
- [Python 3.10 ou mais novo](https://www.python.org/downloads/), com a opção "Add python.exe to PATH" marcada na instalação
- FFmpeg, para converter para MP3 e juntar vídeo e áudio
- Node.js ou Deno, para resolver os desafios em JavaScript do YouTube

## Instalação

```powershell
git clone https://github.com/wellcec/donwload-from-yt.git
cd donwload-from-yt
python -m pip install -U -r requirements.txt
winget install Gyan.FFmpeg
winget install OpenJS.NodeJS.LTS
```

Para criar um atalho na pasta do projeto e na Área de Trabalho:

```powershell
powershell -ExecutionPolicy Bypass -File .\criar_atalho.ps1 -AreaDeTrabalho
```

## Como usar

Abra pelo atalho **Baixar do YouTube** ou rode:

```powershell
python interface.py
```

- **Um vídeo:** cole a URL, escolha o formato e clique em **Baixar**.
- **Vários em sequência:** cole os links, um por linha, e clique em **Baixar todos**. O botão **Parar** interrompe a lista.

Os arquivos ficam na pasta `Downloads`, dentro do projeto.

### Pelo terminal

```powershell
python downloadyt.py "URL_DO_VIDEO" mp3
```

O formato pode ser `mp3` (padrão) ou `mp4`. Sem argumentos, o programa pergunta a URL e o formato.

## Problemas comuns

- **Erro 403 ou downloads que pararam de funcionar:** atualize o yt-dlp com o botão **Atualizar yt-dlp**, que aparece quando um download falha, ou rode `python -m pip install -U "yt-dlp[default]"`.
- **Conferir os requisitos:** rode `python verificar.py`.

## Arquivos

| Arquivo | Função |
| --- | --- |
| `interface.py` | Interface gráfica |
| `downloadyt.py` | Download pelo terminal e opções do yt-dlp |
| `verificar.py` | Verificação dos requisitos |
| `iniciar.ps1` | Confere o Python e abre a interface |
| `criar_atalho.ps1` | Cria o atalho |

## Aviso

Baixe apenas conteúdo que você tem direito de baixar, respeitando os direitos autorais e os termos de uso do YouTube.
