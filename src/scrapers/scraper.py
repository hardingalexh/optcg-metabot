import time
from pathlib import Path

import schedule

from scrapers import leaders, stats


def remove_tmp_png_files():
    for png_file in Path("/app/tmp/").glob("*.png"):
        try:
            png_file.unlink()
        except OSError:
            pass


def job():
    remove_tmp_png_files()
    leaders.scrape()
    stats.scrape()


def main():
    schedule.every().day.at("00:00").do(job)
    job()  # run at startup

    while True:
        schedule.run_pending()
        time.sleep(1)


if __name__ == "__main__":
    main()
