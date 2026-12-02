"""Called by CI only after the website commit has been pushed successfully."""
import json
import os
import time
import urllib.parse
import urllib.request
from news_utils import facebook_queue_path, load_news_file


def wait_for_article(link, timeout=420, interval=15):
    deadline = time.monotonic() + timeout
    url = urllib.parse.urlsplit(link)
    while time.monotonic() < deadline:
        query = '&'.join(filter(None, [url.query, f'_pages_check={time.time_ns()}']))
        probe_url = url._replace(query=query, fragment='').geturl()
        request = urllib.request.Request(
            probe_url, headers={'Cache-Control': 'no-cache'}
        )
        try:
            remaining = deadline - time.monotonic()
            with urllib.request.urlopen(request, timeout=min(15, max(0.1, remaining))) as response:
                if response.status == 200 and urllib.parse.urlsplit(response.geturl()).path == url.path:
                    return True
                status = f'HTTP {response.status}, shtegu {urllib.parse.urlsplit(response.geturl()).path}'
        except urllib.error.HTTPError as error:
            status = f'HTTP {error.code}'
            error.close()
        except (OSError, urllib.error.URLError) as error:
            status = type(error).__name__
        remaining = deadline - time.monotonic()
        print(f'GitHub Pages: {link} — {status} ({max(0, round(remaining))} s të mbetura).', flush=True)
        if remaining > 0:
            time.sleep(min(interval, remaining))
    return False


def main():
    token = os.environ.get('FACEBOOK_PAGE_TOKEN')
    if not token:
        print('Facebook: mungon token-i; publikimi u anashkalua.')
        return
    queue = load_news_file(facebook_queue_path())
    for post in queue:
        if not wait_for_article(post['linku']):
            raise RuntimeError(f"Artikulli ende nuk është online: {post['linku']}")
        data = urllib.parse.urlencode({'message': post['mesazhi'], 'link': post['linku'], 'access_token': token}).encode()
        # Do not log requests, tokens or full exception responses containing credentials.
        try:
            with urllib.request.urlopen(urllib.request.Request('https://graph.facebook.com/v19.0/me/feed', data=data), timeout=30) as response:
                result = json.load(response)
            if not result.get('id'):
                raise RuntimeError('Facebook nuk ktheu ID publikimi.')
            print(f"Facebook: u publikua {post['linku']}")
        except Exception:
            raise RuntimeError('Publikimi në Facebook dështoi; kontrollo token-in dhe konfigurimin.') from None


if __name__ == '__main__':
    main()
