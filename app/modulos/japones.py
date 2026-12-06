"""Japonés → fonemas para las voces japonesas de Kokoro (sin internet).

Lee el texto con pyopenjtalk (paquete opcional pyopenjtalk-plus, trae su diccionario) y convierte la lectura
en kana a los fonemas que usan las voces de Kokoro. La tabla de kana → fonemas y las reglas de っ, ん y ー
están adaptadas de misaki (https://github.com/hexgrad/misaki, licencia Apache 2.0, © hexgrad).
"""
import re
import unicodedata

KANA = {
    'ぁ': 'a', 'あ': 'a', 'ぃ': 'i', 'い': 'i', 'ぅ': 'ɯ', 'う': 'ɯ',
    'ぇ': 'e', 'え': 'e', 'ぉ': 'o', 'お': 'o', 'か': 'ka', 'が': 'ɡa',
    'き': 'kʲi', 'ぎ': 'ɡʲi', 'く': 'kɯ', 'ぐ': 'ɡɯ', 'け': 'ke', 'げ': 'ɡe',
    'こ': 'ko', 'ご': 'ɡo', 'さ': 'sa', 'ざ': 'ʣa', 'し': 'ɕi', 'じ': 'ʥi',
    'す': 'sɨ', 'ず': 'zɨ', 'せ': 'se', 'ぜ': 'ʣe', 'そ': 'so', 'ぞ': 'ʣo',
    'た': 'ta', 'だ': 'da', 'ち': 'ʨi', 'ぢ': 'ʥi', 'つ': 'ʦɨ', 'づ': 'zɨ',
    'て': 'te', 'で': 'de', 'と': 'to', 'ど': 'do', 'な': 'na', 'に': 'ɲi',
    'ぬ': 'nɯ', 'ね': 'ne', 'の': 'no', 'は': 'ha', 'ば': 'ba', 'ぱ': 'pa',
    'ひ': 'çi', 'び': 'bʲi', 'ぴ': 'pʲi', 'ふ': 'ɸɯ', 'ぶ': 'bɯ', 'ぷ': 'pɯ',
    'へ': 'he', 'べ': 'be', 'ぺ': 'pe', 'ほ': 'ho', 'ぼ': 'bo', 'ぽ': 'po',
    'ま': 'ma', 'み': 'mʲi', 'む': 'mɯ', 'め': 'me', 'も': 'mo', 'ゃ': 'ja',
    'や': 'ja', 'ゅ': 'jɯ', 'ゆ': 'jɯ', 'ょ': 'jo', 'よ': 'jo', 'ら': 'ɾa',
    'り': 'ɾʲi', 'る': 'ɾɯ', 'れ': 'ɾe', 'ろ': 'ɾo', 'ゎ': 'βa', 'わ': 'βa',
    'ゐ': 'i', 'ゑ': 'e', 'を': 'o', 'ゔ': 'vɯ', 'ゕ': 'ka', 'ゖ': 'ke',
    'ヷ': 'va', 'ヸ': 'vʲi', 'ヹ': 've', 'ヺ': 'vo', 'いぇ': 'je', 'うぃ': 'βi',
    'うぇ': 'βe', 'うぉ': 'βo', 'きぇ': 'kʲe', 'きゃ': 'kʲa', 'きゅ': 'kʲɨ', 'きょ': 'kʲo',
    'ぎゃ': 'ɡʲa', 'ぎゅ': 'ɡʲɨ', 'ぎょ': 'ɡʲo', 'くぁ': 'kᵝa', 'くぃ': 'kᵝi', 'くぇ': 'kᵝe',
    'くぉ': 'kᵝo', 'ぐぁ': 'ɡᵝa', 'ぐぃ': 'ɡᵝi', 'ぐぇ': 'ɡᵝe', 'ぐぉ': 'ɡᵝo', 'しぇ': 'ɕe',
    'しゃ': 'ɕa', 'しゅ': 'ɕɨ', 'しょ': 'ɕo', 'じぇ': 'ʥe', 'じゃ': 'ʥa', 'じゅ': 'ʥɨ',
    'じょ': 'ʥo', 'ちぇ': 'ʨe', 'ちゃ': 'ʨa', 'ちゅ': 'ʨɨ', 'ちょ': 'ʨo', 'ぢゃ': 'ʥa',
    'ぢゅ': 'ʥɨ', 'ぢょ': 'ʥo', 'つぁ': 'ʦa', 'つぃ': 'ʦʲi', 'つぇ': 'ʦe', 'つぉ': 'ʦo',
    'てぃ': 'tʲi', 'てゅ': 'tʲɨ', 'でぃ': 'dʲi', 'でゅ': 'dʲɨ', 'とぅ': 'tɯ', 'どぅ': 'dɯ',
    'にぇ': 'ɲe', 'にゃ': 'ɲa', 'にゅ': 'ɲɨ', 'にょ': 'ɲo', 'ひぇ': 'çe', 'ひゃ': 'ça',
    'ひゅ': 'çɨ', 'ひょ': 'ço', 'びゃ': 'bʲa', 'びゅ': 'bʲɨ', 'びょ': 'bʲo', 'ぴゃ': 'pʲa',
    'ぴゅ': 'pʲɨ', 'ぴょ': 'pʲo', 'ふぁ': 'ɸa', 'ふぃ': 'ɸʲi', 'ふぇ': 'ɸe', 'ふぉ': 'ɸo',
    'ふゅ': 'ɸʲɨ', 'ふょ': 'ɸʲo', 'みゃ': 'mʲa', 'みゅ': 'mʲɨ', 'みょ': 'mʲo', 'りゃ': 'ɾʲa',
    'りゅ': 'ɾʲɨ', 'りょ': 'ɾʲo', 'ゔぁ': 'va', 'ゔぃ': 'vʲi', 'ゔぇ': 've', 'ゔぉ': 'vo',
    'ゔゅ': 'bʲɨ', 'ゔょ': 'bʲo',
}
SIGNOS = {"。": ".", "、": ",", "？": "?", "！": "!", "「": "“", "」": "”", "『": "“", "』": "”", "：": ":", "；": ";",
          "（": "«", "）": "»", "・": " ", "，": ",", "～": "—", "〜": "—", "?": "?", "!": "!", ".": ".", ",": ","}
SUTEGANA = frozenset("ゃゅょぁぃぅぇぉ")


def disponible() -> bool:
    try:
        import pyopenjtalk  # noqa: F401
        return True
    except ImportError:
        return False


def _a_hiragana(texto: str) -> str:
    return "".join(chr(ord(c) - 96) if "ァ" <= c <= "ヶ" else c for c in texto)


def _mora(anterior, kana, siguiente) -> str:
    if anterior and (anterior + kana) in KANA:
        return KANA[anterior + kana]
    if siguiente and (kana + siguiente) in KANA:
        return ""
    if siguiente and siguiente in SUTEGANA and kana in KANA:
        if kana == "っ":
            return ""
        return KANA[kana][:-1] + KANA.get(siguiente, "")
    if kana in SUTEGANA:
        return ""
    if kana == "ー":
        return "ː"
    if kana == "っ":
        return "ʔ"
    if kana == "ん":
        sig = KANA.get(siguiente or "")
        if sig:
            if sig[0] in "mpb":
                return "m"
            if sig[0] in "kɡ":
                return "ŋ"
            if sig.startswith(("ɲ", "ʨ", "ʥ")):
                return "ɲ"
            if sig[0] in "ntdɾz":
                return "n"
        return "ɴ"
    return KANA.get(kana, "")


def a_fonemas(texto: str) -> str:
    """'今日は暑いですね！' → 'kʲoːwa atsɯi desɯne!'  (necesita pyopenjtalk)."""
    import pyopenjtalk
    texto = unicodedata.normalize("NFKC", texto)
    partes = []
    for palabra in pyopenjtalk.run_frontend(texto):
        superficie = palabra.get("string", "")
        if superficie in SIGNOS or (superficie and all(c in SIGNOS for c in superficie)):
            partes.append("".join(SIGNOS[c] for c in superficie))
            continue
        if superficie.isascii() and superficie.strip():
            partes.append(" " + superficie)
            continue
        lectura = _a_hiragana(palabra.get("pron", "") or "").replace("’", "")
        salida = ""
        for i, kana in enumerate(lectura):
            salida += _mora(lectura[i - 1] if i else None, kana, lectura[i + 1] if i + 1 < len(lectura) else None)
        if salida:
            partes.append(" " + salida)
    fonemas = "".join(partes).strip()
    fonemas = re.sub(r"\s+", " ", fonemas)
    return re.sub(r"\s+([.,?!”»])", r"\1", fonemas)
