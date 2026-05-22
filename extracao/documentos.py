"""
Ingestao deterministica de documentos -> texto bruto.

Estrategia em camadas:
  1. PDF nativo  -> pdfplumber (texto ja embutido).
  2. PDF imagem  -> OCR pagina a pagina (Tesseract via pytesseract), best-effort.
  3. Imagem solta-> OCR direto.
  4. Texto       -> leitura direta (.txt/.md/.csv).

Degrada com graca: se o OCR (binario Tesseract) nao estiver disponivel, paginas
sem texto extraivel viram alerta + confianca baixa, em vez de quebrar o fluxo.
Esta camada NAO interpreta o conteudo -- so entrega texto + metadados de origem.
"""
from __future__ import annotations

from pathlib import Path

try:
    import pdfplumber  # type: ignore
except ImportError:  # pragma: no cover
    pdfplumber = None

try:
    import pytesseract  # type: ignore
    from PIL import Image  # type: ignore  # noqa: F401

    _OCR_DISPONIVEL = True
except Exception:  # pragma: no cover - depende de binario do sistema
    _OCR_DISPONIVEL = False

_EXT_TEXTO = {".txt", ".md", ".csv"}
_EXT_IMAGEM = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}


def _ocr_imagem(img) -> str:
    # tenta portugues; cai para o default se o pacote de idioma nao existir
    try:
        return pytesseract.image_to_string(img, lang="por")
    except Exception:
        return pytesseract.image_to_string(img)


def extrair_texto(caminho: str, resolucao_ocr: int = 300) -> dict:
    """Extrai texto de um documento. Retorna:

    {"texto": str, "metodo": "pdf_nativo|ocr|texto|misto|vazio",
     "paginas": int, "alertas": [str]}
    """
    p = Path(caminho)
    if not p.exists():
        raise FileNotFoundError(f"arquivo nao encontrado: {caminho}")

    ext = p.suffix.lower()
    alertas: list[str] = []

    if ext in _EXT_TEXTO:
        return {
            "texto": p.read_text(encoding="utf-8", errors="replace"),
            "metodo": "texto",
            "paginas": 1,
            "alertas": alertas,
        }

    if ext in _EXT_IMAGEM:
        if not _OCR_DISPONIVEL:
            return {"texto": "", "metodo": "vazio", "paginas": 1,
                    "alertas": ["OCR indisponivel (instale pytesseract + binario Tesseract)"]}
        from PIL import Image  # local p/ nao exigir Pillow quando nao for imagem
        return {"texto": _ocr_imagem(Image.open(p)), "metodo": "ocr", "paginas": 1, "alertas": alertas}

    if ext == ".pdf":
        if pdfplumber is None:
            raise RuntimeError("pdfplumber nao instalado -- pip install pdfplumber")
        partes: list[str] = []
        metodos: set[str] = set()
        with pdfplumber.open(str(p)) as pdf:
            n = len(pdf.pages)
            for i, page in enumerate(pdf.pages, 1):
                texto = page.extract_text() or ""
                if texto.strip():
                    partes.append(texto)
                    metodos.add("pdf_nativo")
                elif _OCR_DISPONIVEL:
                    img = page.to_image(resolution=resolucao_ocr).original
                    partes.append(_ocr_imagem(img))
                    metodos.add("ocr")
                else:
                    alertas.append(f"pagina {i}: sem texto extraivel e OCR indisponivel")
                    metodos.add("vazio")
        metodo = "misto" if len(metodos - {"vazio"}) > 1 else (next(iter(metodos), "vazio"))
        return {"texto": "\n\n".join(partes), "metodo": metodo, "paginas": n, "alertas": alertas}

    raise ValueError(f"extensao nao suportada: {ext}")
