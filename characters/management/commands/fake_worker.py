"""컴피(GPU) 없이 캐릭터 만들기 흐름을 테스트하는 '가짜 생성기'.

진짜 워커와 똑같이 /characters/worker/ 주소로 일을 가져가고, 그림은 기본 캐릭터 4장으로 채워서 올려요.
  실행 (runserver 를 켠 상태에서 터미널 하나 더):
    python manage.py fake_worker                       # 계속 돌기 (Ctrl+C 로 끄기)
    python manage.py fake_worker --once                # 한 건만 처리하고 끝
    python manage.py fake_worker --server http://127.0.0.1:8001
    python manage.py fake_worker --fail                # 실패 처리 테스트 (크레딧 안 깎이는지)
"""
import time

import requests
from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.management.base import BaseCommand, CommandError

from characters.models import POSES


class Command(BaseCommand):
    help = "가짜 캐릭터 생성기: 대기 중인 작업을 기본 캐릭터 그림 4장으로 완료 처리해요 (컴피 없이 테스트용)"

    def add_arguments(self, parser):
        parser.add_argument("--server", default="http://127.0.0.1:8000", help="runserver 주소")
        parser.add_argument("--once", action="store_true", help="한 건만 처리하고 끝내기")
        parser.add_argument("--fail", action="store_true", help="성공 대신 실패로 처리하기")

    def handle(self, *args, **opts):
        token = settings.CHARACTER_WORKER_TOKEN
        if not token:
            raise CommandError("CHARACTER_WORKER_TOKEN 이 비어 있어요 (.env 확인)")
        base = opts["server"].rstrip("/") + "/characters/worker"
        head = {"X-Worker-Token": token}
        images = self._default_images()
        self.stdout.write(f"가짜 생성기 시작 → {base}  (Ctrl+C 로 종료)")

        while True:
            try:
                r = requests.get(f"{base}/next/", headers=head, timeout=10)
            except requests.RequestException:
                self.stdout.write("서버에 연결 안 됨 (runserver 켰나요?) 5초 뒤 다시...")
                time.sleep(5)
                continue
            if r.status_code == 403:
                raise CommandError("토큰이 서버와 달라요 (CHARACTER_WORKER_TOKEN 확인)")
            if r.status_code == 204:
                time.sleep(2)
                continue
            r.raise_for_status()

            job_id = r.json()["id"]
            self.stdout.write(f"작업 {job_id} 가져옴 → 3초 동안 만드는 척...")
            requests.get(f"{base}/{job_id}/photo/", headers=head, timeout=30).raise_for_status()  # 사진 받기 확인
            time.sleep(3)
            if opts["fail"]:
                requests.post(f"{base}/{job_id}/fail/", headers=head, data={"error": "fake_worker --fail 테스트"}, timeout=10)
                self.stdout.write(self.style.WARNING("  실패로 처리했어요"))
            else:
                files = {pose: (f"{pose}.png", data, "image/png") for pose, data in images.items()}
                requests.post(f"{base}/{job_id}/result/", headers=head, files=files, timeout=30).raise_for_status()
                self.stdout.write(self.style.SUCCESS("  완료! 기본 캐릭터 4장을 올렸어요"))
            if opts["once"]:
                return

    def _default_images(self):
        """static/img/default/{base,aha,happy,think}.png (없는 포즈는 base.png)"""
        base_path = finders.find("img/default/base.png")
        if not base_path:
            raise CommandError("static/img/default/base.png 가 없어요")
        images = {}
        for pose in POSES:
            path = finders.find(f"img/default/{pose}.png") or base_path
            with open(path, "rb") as f:
                images[pose] = f.read()
        return images
