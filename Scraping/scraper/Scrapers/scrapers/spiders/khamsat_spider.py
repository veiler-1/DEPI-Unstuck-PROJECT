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
        "https://khamsat.com/requests",
        "https://khamsat.com/requests?page=2",
        "https://khamsat.com/requests?page=3",
        "https://khamsat.com/requests?page=4",
        "https://khamsat.com/requests?page=5",
        "https://khamsat.com/requests?page=6",
        "https://khamsat.com/requests?page=7",
        "https://khamsat.com/requests?page=8",
    ]
    custom_settings = {
        "DOWNLOAD_DELAY": 1,
        "CONCURRENT_REQUESTS": 4,
        "RETRY_TIMES": 3,
        "RETRY_HTTP_CODES": [202, 403, 429, 500, 502, 503, 504],
        "DEFAULT_REQUEST_HEADERS": {"Accept": "text/html,application/xhtml+xml", "Accept-Language": "ar-EG,ar;q=0.9,en;q=0.8", "Referer": "https://khamsat.com/"},
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.seen_urls = set()

    def parse(self, response):
        for a in response.css('a[href*="/requests/"]'):
            href = a.attrib.get("href", "")
            if not re.search(r"/requests/[0-9]+", href):
                continue
            url = response.urljoin(href.split("#")[0])
            if url in self.seen_urls:
                continue
            title = clean_inline(" ".join(a.css("::text").getall()))
            if len(title) < 5:
                continue
            self.seen_urls.add(url)
            item = ProjectItem(platform="خمسات (Khamsat)", title=title, url=url, brief=title, description=title, status="مفتوح", requirements=extract_keywords(title=title, text=title))
            yield response.follow(url, self.parse_details, meta={"item": item}, errback=self.handle_err, dont_filter=True)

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
            "article.entry-body", "main article", ".request-body", ".content",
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
