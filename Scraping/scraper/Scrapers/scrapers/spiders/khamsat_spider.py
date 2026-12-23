import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import re
import scrapy
from scrapers.items import ProjectItem
from scrapers.utils import (
    clean_inline,
    convert_utc_to_local,
    extract_keywords,
    html_to_formatted_text,
    parse_arabic_relative_time,
)


class KhamsatSpider(scrapy.Spider):
    name = "khamsat"
    allowed_domains = ["khamsat.com"]
    output_filename = "khamsat_projects.json"
    start_urls = [
        "https://khamsat.com/community/requests",
        "https://khamsat.com/community/requests?page=2",
        "https://khamsat.com/community/requests?page=3",
        "https://khamsat.com/community/requests?page=4",
        "https://khamsat.com/community/requests?page=5",
        "https://khamsat.com/community/requests?page=6",
        "https://khamsat.com/community/requests?page=7",
        "https://khamsat.com/community/requests?page=8",
    ]
    custom_settings = {
        "DOWNLOAD_DELAY": 0.1,
        "CONCURRENT_REQUESTS": 16,
        "HTTPERROR_ALLOWED_CODES": [202],
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.seen_urls = set()

    def parse(self, response):
        for row in response.css("tr.forum_post"):
            a = row.css("h3.details-head a")
            title = re.sub(r"^عنوان الطلب:\s*", "", clean_inline(a.css("::text").get("")))
            href = a.attrib.get("href", "")
            if not title or not href:
                continue

            url = response.urljoin(href)
            if url in self.seen_urls:
                continue
            self.seen_urls.add(url)

            # وقت النشر الأصلي الدقيق من سمة title (GMT) ثم الوقت النسبي كبديل
            published_at = None
            raw_gmt = row.css("td.details-td ul.details-list span[title]::attr(title)").get("")
            if raw_gmt and "GMT" in raw_gmt.upper():
                converted = convert_utc_to_local(raw_gmt)
                if converted and converted != raw_gmt:
                    published_at = converted

            if not published_at:
                raw_time = next(
                    (
                        clean_inline(t)
                        for t in row.css("ul.details-list span ::text, ul.details-list li ::text").getall()
                        if clean_inline(t).startswith("منذ") and "تفاعل" not in clean_inline(t)
                    ),
                    "",
                )
                if not raw_time:
                    raw_time = next(
                        (
                            clean_inline(t)
                            for t in row.css("span ::text, td ::text").getall()
                            if clean_inline(t).startswith("منذ") and "تفاعل" not in clean_inline(t)
                        ),
                        "",
                    )
                published_at = parse_arabic_relative_time(raw_time) or raw_time if raw_time else None

            # الحالة: طلبات مجتمع خمسات المفتوحة
            row_text = clean_inline(" ".join(row.css("h3.details-head ::text, .badge ::text, .label ::text").getall()))
            status = "مفتوح"
            if any(w in row_text for w in ["مكتمل", "تم الشراء", "تم الاتفاق", "تم التنفيذ", "مغلق", "ملغي"]):
                status = "مكتمل"
            elif any(w in row_text for w in ["قيد التنفيذ", "تحت التنفيذ", "جاري التنفيذ"]):
                status = "تحت التنفيذ"

            # استخراج السعر إن ذُكر صراحة
            price = None
            price_match = re.search(
                r'(?:ميزاني[ةي]|الميزانية|سعر|السعر|مقابل|بـ|بمبلغ|مبلغ|تكلفة)\s*[:=]?\s*(\$?\s*\d+(?:\s*[-–]\s*\d+)?\s*(?:\$|دولار|USD)?)',
                title,
                re.IGNORECASE,
            )
            if price_match:
                price = clean_inline(price_match.group(1))

            # المدة إن ذُكرت صراحة
            duration = None
            dur_match = re.search(
                r'(?:خلال|في غضون|مدة|المدة|في)\s*(\d+\s*(?:يوم|أيام|ايام|ساعة|ساعات|أسبوع|اسبوع|اسابيع|شهر)|يومين|اسبوعين|شهرين)',
                title,
            )
            if dur_match:
                duration = clean_inline(dur_match.group(1))

            row_desc = clean_inline(" ".join(row.css("td.details p::text, .details-desc::text, tr.forum_post p::text").getall()))
            initial_desc = row_desc if len(row_desc) > 10 else title

            keywords = extract_keywords(title=title, text=initial_desc)

            item = ProjectItem(
                platform="خمسات (Khamsat)",
                title=title,
                url=url,
                brief=initial_desc,
                description=initial_desc,
                status=status,
                requirements=keywords,
            )
            if price:
                item["price"] = price
            if duration:
                item["duration"] = duration
            if published_at:
                item["published_at"] = published_at

            yield response.follow(
                url,
                self.parse_details,
                meta={"item": item},
                errback=self.handle_err,
                dont_filter=True,
            )

    def parse_details(self, response):
        item = response.meta.get("item")
        if not item:
            return

        # إذا أعاد السيرفر استجابة فارغة (202 challenge) نُرجع العنصر المستخرج من القائمة بهدوء
        if response.status != 200 or not response.text.strip():
            yield item
            return

        # استخراج وصف الطلب الكامل مع الحفاظ على الفقرات والأسطر الجديدة
        for selector in [
            "article.entry-body",
            ".forum_post-content",
            ".entry-content",
            ".post-content",
            "[class*='post-body']",
            "[class*='entry-body']",
            ".comment_content",
            "#post-content",
        ]:
            fragment = response.css(selector).get("")
            if fragment:
                full_desc = html_to_formatted_text(fragment)
                if len(full_desc) > 15:
                    item["description"] = full_desc
                    item["brief"] = full_desc
                    item["requirements"] = extract_keywords(title=item["title"], text=full_desc)
                    break

        yield item

    def handle_err(self, failure):
        item = failure.request.meta.get("item")
        if item:
            yield item


if __name__ == "__main__":
    from scrapy.crawler import CrawlerProcess
    from scrapy.utils.project import get_project_settings
    os.environ.setdefault("SCRAPY_SETTINGS_MODULE", "scrapers.settings")
    process = CrawlerProcess(get_project_settings())
    process.crawl(KhamsatSpider)
    process.start()
