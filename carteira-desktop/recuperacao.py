# Distribuído sob a licença MIT. Consulte COPYING.
"""Codificação de entropia de 256 bits em 24 palavras com checksum BIP39."""

from hashlib import sha256
from pathlib import Path
from secrets import token_bytes
from unicodedata import normalize


PALAVRAS = tuple(Path(__file__).with_name("bip39-english.txt").read_text(encoding="ascii").splitlines())
INDICES = {palavra: indice for indice, palavra in enumerate(PALAVRAS)}
if len(PALAVRAS) != 2048 or len(INDICES) != 2048:
    raise RuntimeError("Lista BIP39 inválida.")


def gerar_frase():
    entropia = token_bytes(32)
    valor = int.from_bytes(entropia + sha256(entropia).digest()[:1], "big")
    return " ".join(PALAVRAS[(valor >> deslocamento) & 2047] for deslocamento in range(253, -1, -11))


def decodificar(frase):
    palavras = normalize("NFKD", frase).split()
    if len(palavras) != 24:
        raise ValueError("A frase de recuperação deve ter 24 palavras.")
    valor = 0
    try:
        for palavra in palavras:
            valor = (valor << 11) | INDICES[palavra]
    except KeyError:
        raise ValueError("A frase contém uma palavra inválida.") from None
    entropia = (valor >> 8).to_bytes(32, "big")
    if valor & 255 != sha256(entropia).digest()[0]:
        raise ValueError("A frase de recuperação falhou na validação.")
    return entropia


def copiar_frase_windows(janela, frase):
    """Publica texto Unicode e a exclusão do histórico na mesma operação."""
    import ctypes as c
    from ctypes import wintypes as w

    user = c.WinDLL("user32", use_last_error=True)
    memoria = c.WinDLL("kernel32", use_last_error=True)
    user.OpenClipboard.argtypes = [w.HWND]
    user.RegisterClipboardFormatW.argtypes = [w.LPCWSTR]
    user.RegisterClipboardFormatW.restype = w.UINT
    user.SetClipboardData.argtypes = [w.UINT, w.HANDLE]
    user.SetClipboardData.restype = w.HANDLE
    memoria.GlobalAlloc.argtypes = [w.UINT, c.c_size_t]
    memoria.GlobalAlloc.restype = w.HGLOBAL
    memoria.GlobalLock.argtypes = [w.HGLOBAL]
    memoria.GlobalLock.restype = c.c_void_p
    memoria.GlobalUnlock.argtypes = [w.HGLOBAL]
    memoria.GlobalFree.argtypes = [w.HGLOBAL]
    memoria.GlobalFree.restype = w.HGLOBAL

    formato = user.RegisterClipboardFormatW("ExcludeClipboardContentFromMonitorProcessing")
    if not formato or not user.OpenClipboard(janela):
        raise c.WinError(c.get_last_error())
    try:
        if not user.EmptyClipboard():
            raise c.WinError(c.get_last_error())
        # Coloque a proteção antes do texto, para evitar publicar a frase se ela falhar.
        for tipo, dados in ((formato, bytes(4)), (13, (frase + "\0").encode("utf-16-le"))):
            bloco = memoria.GlobalAlloc(0x0002, len(dados))  # GMEM_MOVEABLE
            if not bloco:
                raise c.WinError(c.get_last_error())
            try:
                ponteiro = memoria.GlobalLock(bloco)
                if not ponteiro:
                    raise c.WinError(c.get_last_error())
                c.memmove(ponteiro, dados, len(dados))
                memoria.GlobalUnlock(bloco)
                if not user.SetClipboardData(tipo, bloco):
                    raise c.WinError(c.get_last_error())
                bloco = None  # O Windows assume a propriedade do bloco.
            finally:
                if bloco:
                    memoria.GlobalFree(bloco)
    finally:
        user.CloseClipboard()
