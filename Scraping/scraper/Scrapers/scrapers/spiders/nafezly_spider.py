import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import json, re
import scrapy
from scrapers.items import ProjectItem
from scrapers.utils import (
    clean_inline,
    clean_multiline,
    extract_keywords,
    html_to_formatted_text,
    parse_arabic_relative_time,
)


def get_schema(response):
    for script in response.css('script[type*="json"]::text').getall():
        if '"JobPosting"' in script:
            try:
                # Nafezly JSON-LD embeds raw newlines inside description strings
                d = json.loads(script, strict=False)
                if d.get("@type") == "JobPosting":
                    return d
            except Exception:
                pass
    return {}


def get_desc(response, job):
    # 1. من schema.org JobPosting description (يحافظ على الأسطر الجديدة والفقرات والقوائم كما بالموقع)
    desc = clean_multiline(job.get("description", ""))
    if desc and len(desc) > 25:
        return desc

    # 2. من حاوية تفاصيل المشروع مباشرة مع تحويل الـ HTML لنص منسق بالأسطر الجديدة
    for selector in [
        "#project-content",
        ".project-content",
        ".project-description",
        "[class*='project-details']",
    ]:
        fragment = response.css(selector).get("")
        if fragment:
            extracted = html_to_formatted_text(fragment)
            if len(extracted) > 20:
                return extracted

    # 3. من meta description tag
    desc = clean_multiline(response.css('meta[name="description"]::attr(content)').get(""))
    if desc and len(desc) > 30:
        return desc

    # 4. من og:description
    desc = clean_multiline(response.css('meta[property="og:description"]::attr(content)').get(""))
    if desc and len(desc) > 30:
        return desc

    return ""


class NafezlySpider(scrapy.Spider):
    name = "nafezly"
    allowed_domains = ["nafezly.com", "www.nafezly.com"]
    output_filename = "nafezly_projects.json"
    start_urls = [
        "https://www.nafezly.com/projects",
        "https://www.nafezly.com/projects?page=2",
        "https://www.nafezly.com/projects?page=3",
        "https://www.nafezly.com/projects?page=4",
        "https://www.nafezly.com/projects?page=5",
        "https://www.nafezly.com/projects?page=6",
        "https://www.nafezly.com/projects?page=7",
        "https://www.nafezly.com/projects?page=8",
    ]
    custom_settings = {"DOWNLOAD_DELAY": 2, "CONCURRENT_REQUESTS": 1, "RETRY_TIMES": 3, "RETRY_HTTP_CODES": [403, 429, 500, 502, 503, 504], "DEFAULT_REQUEST_HEADERS": {"Accept": "text/html,application/xhtml+xml", "Accept-Language": "ar-EG,ar;q=0.9,en;q=0.8", "Referer": "https://www.nafezly.com/"}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.seen_urls = set()

    def parse(self, response):
        for a in response.xpath('//a[contains(@href, "/project/")]'):
            url = response.urljoin(a.attrib.get("href", ""))
            if any(c.isdigit() for c in url) and url not in self.seen_urls and not url.endswith("/create-guest"):
                self.seen_urls.add(url)
                yield response.follow(url, self.parse_project, dont_filter=True)

    def parse_project(self, response):
        job = get_schema(response)
        item = ProjectItem(platform="نفذلي (Nafezly)", url=response.url)
        title = clean_inline(job.get("title", "")) or clean_inline(" ".join(response.css("h1 ::text").getall()))
        item["title"] = title

        # 1. تحديد حالة المشروع بدقة (مفتوح / تحت التنفيذ / مكتمل)
        raw_status = ""
        for node in response.xpath('//*[contains(text(),"حالة المشروع") or contains(text(),"الحالة")]/parent::*'):
            raw_status = clean_inline(" ".join(node.css("::text").getall()))
            if raw_status:
                break

        if not raw_status:
            raw_status = clean_inline(" ".join(response.css(".project-status ::text, .badge ::text, [class*='status'] ::text").getall()))

        status = "مفتوح"
        if any(w in raw_status for w in ["مكتمل", "منتهي", "مغلق", "ملغي"]):
            status = "مكتمل"
        elif any(w in raw_status for w in ["قيد التنفيذ", "تحت التنفيذ", "جاري"]):
            status = "تحت التنفيذ"
        item["status"] = status

        # 2. السعر الحقيقي فقط (بدون أي أرقام وهمية)
        price = ""
        for node in response.xpath('//*[contains(text(),"الميزانية")]/parent::*'):
            m = re.search(r'(\d+(?:\s*[-–]\s*\d+)?\s*\$)', " ".join(node.css("::text").getall()))
            if m:
                price = clean_inline(m.group(1))
                break
        if not price and job.get("baseSalary"):
            val = job["baseSalary"].get("value", {}).get("value")
            if val:
                price = f"{val} {job.get('salaryCurrency', 'USD')}"
        if price:
            item["price"] = price

        # 3. مدة التنفيذ
        duration = ""
        dur_nodes = response.xpath('//*[contains(text(),"المدة المتاحة") or contains(text(),"مدة التنفيذ")]/parent::*')
        for node in dur_nodes:
            raw_text = clean_inline(" ".join(node.css("::text").getall()))
            m = re.search(r'(\d+)\s*(?:يوم|أيام|ايام|ساعة|ساعات|شهر|أسبوع|اسبوع)', raw_text)
            if m:
                duration = m.group(0)
                break
        if not duration and job.get("workHours"):
            duration = f"{job.get('workHours')} أيام"
        if duration:
            item["duration"] = duration

        # 4. تاريخ النشر
        raw_pub = ""
        for node in response.xpath('//*[contains(text(),"تاريخ النشر")]/parent::*'):
            txts = [t.strip() for t in node.css("::text").getall()
                    if t.strip() and t.strip() != "تاريخ النشر"]
            if txts:
                raw_pub = " ".join(txts)
                break

        dt = ""
        if raw_pub:
            dt = parse_arabic_relative_time(raw_pub)
        if not dt and job.get("datePosted"):
            norm_date = re.sub(r"\s*-\s*", "-", clean_inline(job.get("datePosted", "")))
            if norm_date:
                dt = f"{norm_date} 00:00:00"
        if dt:
            item["published_at"] = dt
        elif raw_pub:
            item["published_at"] = raw_pub

        # 5. تفاصيل المشروع الكاملة بدون قسم العروض (Full Project Details)
        desc = get_desc(response, job)
        if not desc:
            desc = title
        item["brief"] = desc
        item["description"] = desc

        # 6. استخراج المهارات والكلمات المفتاحية بدقة عالية
        raw_s = job.get("skills", [])
        raw_skills = [clean_inline(s) for s in (raw_s.split(",") if isinstance(raw_s, str) else raw_s) if clean_inline(s)]
        if not raw_skills:
            raw_skills = [clean_inline(s) for s in response.css('a[href*="skill"]::text, .tag::text, .badge::text').getall()]
        keywords = extract_keywords(title=title, text=desc, existing_tags=raw_skills)
        item["requirements"] = keywords

        yield item


if __name__ == "__main__":
    from scrapy.crawler import CrawlerProcess
    from scrapy.utils.project import get_project_settings
    os.environ.setdefault("SCRAPY_SETTINGS_MODULE", "scrapers.settings")
    process = CrawlerProcess(get_project_settings())
    process.crawl(NafezlySpider)
    process.start()
