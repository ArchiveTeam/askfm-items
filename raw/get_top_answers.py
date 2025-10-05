import functools
import multiprocessing
import multiprocessing.dummy
import os
import re
import time
import typing

import requests
import zstandard

DIR = 'top_answers'
START_URL = 'https://ask.fm/top-answers'


def get_url(url: str, extract_answers: bool = False) -> typing.Union[str, typing.List[str]]:
    print(url)
    while True:
        try:
            response = requests.get(url)
            assert response.status_code == 200
            break
        except Exception:
            time.sleep(10)
            continue
    if '?' not in url:
        url += '?'
    url_base, params = url.split('?', 1)
    path = os.path.join(DIR,*url_base.split('/')[4:])
    if not os.path.isdir(path):
        os.makedirs(path)
    if len(params) == 0:
        file_path = os.path.join(path, 'index')
    else:
        assert params.count('=') == 1 and 'page=' in params
        file_path = os.path.join(path, params)
    with zstandard.open(file_path+'.html.zst', 'wb') as f:
        f.write(response.content)
    if extract_answers:
        items = {
            'answer:{}:{}'.format(*data)
            for data in re.findall(r'"https?://ask\.fm/([^/]+)/answers/([0-9]+)"', response.text)
        }
        with zstandard.open(file_path+'_items-answer.txt.zst', 'w') as f:
            f.write('\n'.join(items))
        return len(items)
    return response.text


def get_dates(url: str) -> typing.Iterator[str]:
    response = get_url(url)
    urls = []
    results = []
    for newurl in re.findall(
        r'"(https://ask\.fm/top-answers/20[012][0-9](?:/1?[1-9](?:/[123]?[1-9])?)?)"',
        response
    ):
        if newurl.count('/') > url.count('/'):
            if newurl.count('/') == 6:
                results.append(newurl)
            else:
                urls.append(newurl)
    with multiprocessing.dummy.Pool(10) as p:
        for result in p.map(get_dates, sorted(urls)):
            results.extend(result)
    return results


def get_pages(date_url: str) -> typing.List[str]:
    response = get_url(date_url)
    max_page = 0
    for result in re.findall(r'"([^"]+\?page=[0-9]+)"', response):
        if result.split('/', 1)[1].startswith(date_url.split('/', 3)[-1]):
            page_num = int(result.split('=')[-1])
            if page_num > max_page:
                max_page = page_num
    return ['{}?page={}'.format(date_url, i) for i in range(1, max_page+1)]


def get_answers():
    page_urls = []
    date_urls = get_dates(START_URL)
    with multiprocessing.Pool(200) as p:
        for results in p.map(get_pages, sorted(date_urls), chunksize=1):
            print(results[0])
            page_urls.extend(results)
    print(len(page_urls))
    time.sleep(10)
    with multiprocessing.Pool(200) as p:
        p.map(
            functools.partial(get_url, extract_answers=True),
            sorted(page_urls),
            chunksize=1
        )


if __name__ == '__main__':
    get_answers()


