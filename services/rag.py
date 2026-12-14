"""本地知识库检索：Markdown 切块 + BM25。"""
from __future__ import annotations

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

try:
    import jieba

    jieba.setLogLevel(logging.WARNING)
    for _word in (
        "帮信",
        "帮信罪",
        "校园贷",
        "裸聊",
        "刷单",
        "跑分",
        "断卡",
        "钓鱼网站",
        "安全账户",
        "共享屏幕",
        "验证码",
        "反诈",
        "国家反诈中心",
    ):
        jieba.add_word(_word)
except ImportError:  # 没有 jieba 时退回字符 bigram
    jieba = None

_CN_BLOCK = re.compile(r"[\u4e00-\u9fff]+")
_ALNUM_BLOCK = re.compile(r"[a-zA-Z0-9_]+")
_URL_RE = re.compile(r"https?://[^\s>]+")

# 常见虚词/疑问词，避免“怎么/我/是”等词把无关片段顶到前面。
_STOPWORDS = {
    "的", "了", "我", "你", "他", "她", "它", "们", "是", "在", "有", "和", "就",
    "不", "人", "都", "一", "上", "也", "很", "到", "说", "要", "去", "会", "着",
    "看", "好", "这", "那", "吗", "呢", "吧", "啊", "请", "咋", "啥", "该",
    "怎么", "如何", "什么", "为什么", "是不是", "可以", "这个", "那个", "一下",
    "一般", "正常", "真的", "应该", "需要", "有没有", "怎么办", "帮我", "请问",
    "我们", "你们", "他们", "自己", "现在", "今天", "如果", "但是", "因为",
    "所以", "然后", "还是", "或者", "以及", "已经", "可能", "不能", "不要",
    "没有", "知道", "告诉", "一个", "一些", "这种", "那种", "怎样", "哪些",
    "内容", "情况", "问题", "时候",
}


def token_weight(token: str) -> float:
    """双字中文词权重高于单字，降低单字噪声。"""
    if len(token) == 1 and "\u4e00" <= token <= "\u9fff":
        return 0.25
    if len(token) == 2 and all("\u4e00" <= char <= "\u9fff" for char in token):
        return 1.2
    return 1.0


@dataclass
class Chunk:
    chunk_id: int
    title: str
    source_file: str
    source_note: str
    url: str
    retrieval: bool
    text: str
    tokens: list[str]


@dataclass
class SearchResult:
    score: float
    chunk: Chunk


def tokenize(text: str) -> list[str]:
    """优先用 jieba 分词；保留 token 内部 bigram 以支持部分匹配。"""
    text = text.lower()
    tokens: list[str] = []

    if jieba is not None:
        for token in jieba.lcut(text, cut_all=False):
            token = token.strip()
            if not token or token in _STOPWORDS:
                continue
            if _CN_BLOCK.fullmatch(token):
                tokens.append(token)
                if len(token) > 2:
                    tokens.extend(
                        token[i : i + 2] for i in range(len(token) - 1)
                    )
            elif _ALNUM_BLOCK.fullmatch(token):
                tokens.append(token)
    else:
        for block in _CN_BLOCK.findall(text):
            tokens.extend(block)
            tokens.extend(block[i : i + 2] for i in range(len(block) - 1))
        tokens.extend(_ALNUM_BLOCK.findall(text))

    tokens.extend(_ALNUM_BLOCK.findall(text))
    return [token for token in tokens if token not in _STOPWORDS]


def _parse_markdown(path: Path) -> tuple[str, str, str, str, bool]:
    raw = path.read_text(encoding="utf-8")
    title = path.stem
    notes: list[str] = []
    url = ""
    body_lines: list[str] = []
    title_found = False
    retrieval = True

    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.startswith("# ") and not title_found:
            title = stripped[2:].strip()
            title_found = True
            continue
        if stripped.startswith(">"):
            meta = stripped.lstrip(">").strip()
            if meta:
                if "检索：否" in meta or "检索:否" in meta or "检索：false" in meta:
                    retrieval = False
                cleaned = meta.rstrip("。；; ")
                if cleaned:
                    notes.append(cleaned)
                match = _URL_RE.search(meta)
                if match and not url:
                    url = match.group(0).rstrip("。，；;)>")
            continue
        body_lines.append(line)

    return title, "；".join(notes), url, "\n".join(body_lines).strip(), retrieval


def _split_long_block(block: str, max_len: int) -> list[str]:
    sentences = re.split(r"(?<=[。！？；\n])", block)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(sentence) > max_len:
            if current:
                chunks.append(current.strip())
                current = ""
            for start in range(0, len(sentence), max_len):
                chunks.append(sentence[start : start + max_len].strip())
            continue
        if current and len(current) + len(sentence) + 1 > max_len:
            chunks.append(current.strip())
            current = sentence
        else:
            current = f"{current}{sentence}" if current else sentence
    if current.strip():
        chunks.append(current.strip())
    return chunks


def _is_heading_only(block: str) -> bool:
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    return bool(lines) and all(line.startswith("#") for line in lines)


def split_into_chunks(text: str, max_len: int = 420) -> list[str]:
    blocks = [block.strip() for block in re.split(r"\n\s*\n", text) if block.strip()]

    # 把“只有标题”的块和后面的正文合并，避免标题单独成为一个片段。
    merged: list[str] = []
    index = 0
    while index < len(blocks):
        block = blocks[index]
        if _is_heading_only(block):
            parts = [block]
            index += 1
            while index < len(blocks) and _is_heading_only(blocks[index]):
                parts.append(blocks[index])
                index += 1
            if index < len(blocks):
                parts.append(blocks[index])
                index += 1
            merged.append("\n\n".join(parts))
        else:
            merged.append(block)
            index += 1
    blocks = merged

    chunks: list[str] = []
    current = ""
    for block in blocks:
        if block.startswith("#") and current:
            chunks.append(current.strip())
            current = ""
        if len(block) > max_len:
            if current:
                chunks.append(current.strip())
                current = ""
            chunks.extend(_split_long_block(block, max_len))
            continue
        if current and len(current) + len(block) + 2 > max_len:
            chunks.append(current.strip())
            current = block
        else:
            current = f"{current}\n\n{block}".strip() if current else block
    if current.strip():
        chunks.append(current.strip())
    return [chunk for chunk in chunks if chunk.strip()]


def load_chunks(kb_dir: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    if not kb_dir.exists():
        return chunks
    for path in sorted(kb_dir.glob("*.md")):
        title, note, url, body, retrieval = _parse_markdown(path)
        for text in split_into_chunks(body):
            chunks.append(
                Chunk(
                    chunk_id=len(chunks),
                    title=title,
                    source_file=path.name,
                    source_note=note,
                    url=url,
                    retrieval=retrieval,
                    text=text,
                    tokens=tokenize(f"{title}\n{text}"),
                )
            )
    return chunks


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.doc_tokens = [chunk.tokens for chunk in chunks]
        self.doc_lengths = [len(tokens) for tokens in self.doc_tokens]
        self.avg_length = (
            sum(self.doc_lengths) / len(self.doc_lengths) if self.doc_lengths else 0.0
        )
        self.idf: dict[str, float] = {}
        self.term_frequencies = [Counter(tokens) for tokens in self.doc_tokens]

        if chunks:
            doc_freq: Counter[str] = Counter()
            for tokens in self.doc_tokens:
                doc_freq.update(set(tokens))
            total = len(chunks)
            for token, count in doc_freq.items():
                self.idf[token] = math.log(1 + (total - count + 0.5) / (count + 0.5))

    def search(self, query: str, top_k: int = 4) -> list[SearchResult]:
        if not self.chunks:
            return []
        query_counter = Counter(tokenize(query))
        if not query_counter:
            return []

        results: list[SearchResult] = []
        for index, term_freq in enumerate(self.term_frequencies):
            score = 0.0
            doc_len = self.doc_lengths[index]
            for token, query_count in query_counter.items():
                freq = term_freq.get(token, 0)
                if freq == 0:
                    continue
                idf = self.idf.get(token, 0.0)
                denominator = freq + self.k1 * (
                    1 - self.b + self.b * doc_len / (self.avg_length or 1.0)
                )
                score += (
                    idf
                    * (freq * (self.k1 + 1) / denominator)
                    * query_count
                    * token_weight(token)
                )
            if score > 0:
                results.append(SearchResult(score=score, chunk=self.chunks[index]))

        results.sort(key=lambda item: item.score, reverse=True)
        return results[:top_k]
