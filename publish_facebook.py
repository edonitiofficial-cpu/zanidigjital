"""Called by CI only after the website commit has been pushed successfully."""
import json
import os
import time
import urllib.parse
import urllib.request
from news_utils import facebook_queue_path, load_news_file


# Includes time spent building and deploying the pushed revision.
def wait_for_article(link, timeout=12 * 60, interval=15):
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
                    print(f'GitHub Pages: {link} — HTTP 200.', flush=True)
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


def publish_post(post, token):
    link = post['linku']
    data = urllib.parse.urlencode({
        'message': post['mesazhi'], 'link': link, 'access_token': token,
    }).encode()
    request = urllib.request.Request(
        'https://graph.facebook.com/v25.0/me/feed',
        data=data,
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        details = [f'HTTP {error.code}']
        # Log only numeric Meta error fields. The message may contain credentials.
        with error:
            try:
                payload = json.load(error)
            except (ValueError, OSError):
                payload = None
        graph_error = payload.get('error') if isinstance(payload, dict) else None
        if isinstance(graph_error, dict):
            for key in ('code', 'error_subcode'):
                value = graph_error.get(key)
                if type(value) is int:
                    details.append(f'{key}={value}')
        raise RuntimeError(f"Facebook: {link} — {', '.join(details)}.") from None
    except OSError as error:
        raise RuntimeError(f'Facebook: {link} — gabim rrjeti ({type(error).__name__}).') from None
    except ValueError:
        raise RuntimeError(f'Facebook: {link} — përgjigje e pavlefshme nga Graph API.') from None
    if not isinstance(result, dict) or not result.get('id'):
        raise RuntimeError(f'Facebook: {link} — Graph API nuk ktheu ID publikimi.')
    print(f'Facebook: u publikua {link}.')


def main():
    token = os.environ.get('FACEBOOK_PAGE_TOKEN')
    if not token:
        print('Facebook: mungon token-i; publikimi u anashkalua.')
        return
    queue = load_news_file(facebook_queue_path())
    for post in queue:
        if not wait_for_article(post['linku']):
            raise RuntimeError(f"Artikulli ende nuk është online: {post['linku']}")
        publish_post(post, token)


if __name__ == '__main__':
    main()
