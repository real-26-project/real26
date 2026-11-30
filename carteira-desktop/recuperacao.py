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
