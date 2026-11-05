"""
EML Viewer - Core 단위 테스트
실행: python -m unittest test_eml_parser -v
(local_test/ 폴더에 실제 .eml 파일이 있으면 실제 메일 파싱 테스트도 함께 수행)
"""

import base64
import glob
import os
import shutil
import sys
import tempfile
import unittest
from email.message import EmailMessage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core import attachment_store
from core.charset_utils import decode_bytes, decode_header_value
from core.eml_parser import format_size, parse_bytes, parse_eml, parse_summary
from core.html_builder import (
    build_html_body,
    build_print_document,
    count_remote_refs,
    html_to_text,
    text_to_html,
)

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def make_rich_email():
    """HTML + 텍스트 + 인라인 이미지 + 한글 첨부파일 + 첨부 메일을 가진 샘플"""
    msg = EmailMessage()
    msg["Subject"] = "[테스트] 한글 제목입니다 - 견적서 송부"
    msg["From"] = "홍길동 <hong@example.com>"
    msg["To"] = "'이몽룡' <lee@example.com>, 김철수 <kim@example.com>"
    msg["Cc"] = "\"Park, Young\" <park@example.com>"
    msg["Date"] = "Wed, 04 Nov 2026 16:36:02 +0900"
    msg.set_content("안녕하세요.\n자세한 내용은 https://example.com/a?b=1&c=2 참고하세요.\n> 이전 메일 인용")
    msg.add_alternative(
        '<html><head><meta charset="euc-kr"></head><body><p>안녕하세요</p>'
        '<img src="cid:logo@test"><img src="https://tracker.example.com/p.gif"></body></html>',
        subtype="html",
    )
    msg.get_payload()[1].add_related(PNG_1PX, maintype="image", subtype="png", cid="<logo@test>", filename="logo.png")
    msg.add_attachment(b"%PDF-1.4 test", maintype="application", subtype="pdf", filename="견적서 (최종).pdf")

    inner = EmailMessage()
    inner["Subject"] = "원본 메일"
    inner["From"] = "a@example.com"
    inner.set_content("inner body")
    msg.add_attachment(inner)
    return msg.as_bytes()


class CharsetTests(unittest.TestCase):
    def test_ks_c_5601_alias(self):
        self.assertEqual(decode_bytes("테스트문자열".encode("cp949"), "ks_c_5601-1987"), "테스트문자열")

    def test_wrong_declared_charset_fallback(self):
        # UTF-8 바이트인데 euc-kr로 잘못 선언된 경우에도 복원
        self.assertEqual(decode_bytes("한글".encode("utf-8"), "euc-kr"), "한글")

    def test_split_encoded_words(self):
        raw = "=?UTF-8?B?W+qzteyngOyCrO2VrV0g7Iuc?=\r\n\t=?UTF-8?B?7Iqk7YWcIOygkOqygCDslYjrgrQ=?="
        self.assertEqual(decode_header_value(raw), "[공지사항] 시스템 점검 안내")

    def test_raw_8bit_euckr_header(self):
        raw = b"Subject: " + "깨짐 없는 제목".encode("cp949") + b"\r\nFrom: " + "성춘향".encode("cp949") + b" <a@b.c>\r\n\r\nbody"
        parsed = parse_bytes(raw)
        self.assertEqual(parsed.subject, "깨짐 없는 제목")
        self.assertEqual(parsed.sender[0].name, "성춘향")


class ParserTests(unittest.TestCase):
    def setUp(self):
        self.parsed = parse_bytes(make_rich_email(), path="sample.eml")

    def test_headers(self):
        p = self.parsed
        self.assertEqual(p.subject, "[테스트] 한글 제목입니다 - 견적서 송부")
        self.assertEqual(p.sender[0].display(), "홍길동 <hong@example.com>")
        self.assertEqual([a.name for a in p.to], ["이몽룡", "김철수"])
        self.assertEqual(p.cc[0].name, "Park, Young")
        self.assertIn("(수)", p.date_display)

    def test_bodies(self):
        self.assertIn("안녕하세요", self.parsed.html)
        self.assertIn("이전 메일 인용", self.parsed.text)

    def test_attachments_and_inline(self):
        visible = [a.filename for a in self.parsed.visible_attachments]
        self.assertIn("견적서 (최종).pdf", visible)
        self.assertNotIn("logo.png", visible)  # 본문에서 참조되는 인라인 이미지는 첨부 목록 제외
        self.assertIn("logo@test", self.parsed.inline_parts)
        self.assertEqual(self.parsed.inline_parts["logo@test"].data, PNG_1PX)

    def test_attached_message(self):
        msgs = [a for a in self.parsed.visible_attachments if a.is_message]
        self.assertEqual(len(msgs), 1)
        self.assertTrue(msgs[0].filename.endswith(".eml"))
        self.assertEqual(parse_bytes(msgs[0].data).subject, "원본 메일")

    def test_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.eml")
            with open(path, "wb") as f:
                f.write(make_rich_email())
            s = parse_summary(path)
            self.assertEqual(s.subject, "[테스트] 한글 제목입니다 - 견적서 송부")
            self.assertEqual(s.sender, "홍길동")
            self.assertTrue(s.has_attachment)


class HtmlBuilderTests(unittest.TestCase):
    def setUp(self):
        self.parsed = parse_bytes(make_rich_email())

    def test_cid_rewrite_and_charset(self):
        doc = build_html_body(self.parsed, "abc123")
        self.assertIn('src="eml://abc123/cid/logo%40test"', doc)
        self.assertNotIn("euc-kr", doc)
        self.assertTrue(doc.startswith('<meta charset="utf-8">'))

    def test_remote_count(self):
        self.assertEqual(count_remote_refs(self.parsed.html), 1)
        self.assertEqual(count_remote_refs('<div style="background:url(\'http://x/y.png\')">'), 1)

    def test_text_to_html_linkify(self):
        out = text_to_html("링크 https://example.com/a?b=1&c=2. 끝 <script>")
        self.assertIn('<a href="https://example.com/a?b=1&amp;c=2">', out)
        self.assertIn("</a>. 끝 &lt;script&gt;", out)

    def test_html_to_text(self):
        self.assertEqual(html_to_text("<style>p{}</style><p>가</p><p>나<br>다</p>"), "가\n\n나\n다")

    def test_print_document_has_header(self):
        doc = build_print_document(self.parsed, "tok", "html")
        self.assertLess(doc.find("보낸 사람"), doc.find("안녕하세요"))
        self.assertIn("견적서 (최종).pdf", doc)


class AttachmentStoreTests(unittest.TestCase):
    def test_safe_filename(self):
        self.assertEqual(attachment_store.safe_filename("..\\..\\evil:name?.pdf"), "evil_name_.pdf")
        self.assertEqual(attachment_store.safe_filename("CON.txt"), "_CON.txt")
        self.assertEqual(attachment_store.safe_filename(""), "attachment")

    def test_unique_path_and_save_all(self):
        parsed = parse_bytes(make_rich_email())
        att = parsed.visible_attachments[0]
        tmp = tempfile.mkdtemp()
        try:
            saved = attachment_store.save_all([att, att], tmp)
            self.assertEqual([os.path.basename(p) for p in saved], ["견적서 (최종).pdf", "견적서 (최종) (1).pdf"])
        finally:
            shutil.rmtree(tmp)

    def test_risky(self):
        self.assertTrue(attachment_store.is_risky("invoice.pdf.exe"))
        self.assertFalse(attachment_store.is_risky("견적서.pdf"))

    def test_format_size(self):
        self.assertEqual(format_size(130419), "127 KB")
        self.assertEqual(format_size(5 * 1024 * 1024), "5.0 MB")


LOCAL_SAMPLES = sorted(glob.glob(os.path.join(BASE_DIR, "local_test", "*.eml")))


@unittest.skipUnless(LOCAL_SAMPLES, "local_test/*.eml 샘플 없음")
class LocalSampleTests(unittest.TestCase):
    def test_parse_all_local_samples(self):
        for path in LOCAL_SAMPLES:
            with self.subTest(path=os.path.basename(path)):
                p = parse_eml(path)
                self.assertTrue(p.subject)
                self.assertTrue(p.html or p.text)
                # 본문에서 참조하는 cid 이미지는 모두 찾을 수 있어야 함
                doc = build_html_body(p, "t") if p.html else ""
                self.assertNotIn("cid:", doc.lower())
                for att in p.visible_attachments:
                    self.assertTrue(att.filename)
                    self.assertGreater(att.size, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)

