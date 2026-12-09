name: 自动生成 all-1.m3u

on:
  workflow_dispatch:
  schedule:
    # 北京时间 05:30、16:30
    - cron: "30 21 * * *"
    - cron: "30 8 * * *"

permissions:
  contents: write

concurrency:
  group: update-all-1-m3u
  cancel-in-progress: false

jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout jokerone
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Generate all-1.m3u
        run: python scripts/update_all.py

      - name: Commit all-1.m3u
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add all-1.m3u
          if git diff --cached --quiet; then
            echo "all-1.m3u 没有变化，无需提交。"
          else
            git commit -m "自动更新 all-1.m3u"
            git push
          fi
