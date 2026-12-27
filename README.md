# Local Meta export

**Turn your Facebook or Instagram data export into a private, searchable archive that opens in any browser.**

Meta lets you download everything you ever posted, but the result is a pile of ZIP files with numbered folders, broken letters and pictures without dates. This app sorts it into clean folders and builds an offline viewer with your timeline, stories, photos, messages and statistics.

Everything runs on your own computer. No account, no upload, no AI.

![Timeline of a demo archive with a cover picture, an activity chart and posts](docs/timeline.png)

*All pictures and people in these screenshots are invented by the demo script.*

## Quick start

1. Install [Python 3.10 or newer](https://www.python.org/downloads/).
2. [Download this project](https://github.com/Ihnatov-yuri/Local-Meta-export/archive/refs/heads/main.zip) and unpack it.
3. Start it:
   - **macOS:** double-click `start.command`. If macOS blocks it, right-click the file and choose Open.
   - **Windows:** double-click `start.bat`.
   - **Linux:** run `./start.command`.
4. A page opens in your browser. Choose your export and press **Build archive**.

The first start downloads one library (Pillow). After that the app works without internet.

![Start page that lists the exports found in the Downloads folder](docs/start.png)

## Get your export from Meta

1. Open [Accounts Center](https://accountscenter.meta.com/info_and_permissions/dl_your_info), then **Export your information** and **Create export**.
2. Choose Facebook or Instagram, then **Export to device**.
3. Set **Format: JSON**, **Date range: All time** and **Media quality: High**. The default HTML format does not work here.
4. When Meta tells you the files are ready, download **all parts** to your Downloads folder. Do not unpack or rename them. The download links expire after a few days.

Request Facebook and Instagram separately. Each one gets its own archive.

## What you get

| Folder | Content |
| --- | --- |
| `START HERE.html` | The offline viewer |
| `Photos`, `Videos`, `Stories` | Sorted by year, with the date in every file name |
| `Messages` | One folder per chat, with a text file and all media |
| `Texts` | Posts and comments per year, story texts, friends or followers |
| `Raw data (private)` | The original JSON files and a list that maps every file to its source |

**In the viewer**

- Timeline of posts, stories and photos, with an activity chart to jump through the years
- Stories with highlights and a full-screen player
- All chats, with search inside every conversation
- Photo and video grids, comments and "On this day"
- Insights: activity per year, your daily rhythm, reply speed, active chats and more
- Stored data: ads, logins, devices, searches and other records Meta kept about you

| | |
| --- | --- |
| ![Feed with photo collages](docs/feed.png) | ![Stories with highlights](docs/stories.png) |
| ![Messages](docs/messages.png) | ![Insights](docs/insights.png) |

Instagram archives get their own colours:

![Instagram archive](docs/instagram.png)

**Repairs on the way**

- Puts dates, captions, camera names and GPS positions from the export back into JPEG files, and dates into MP4 files. The picture data itself is not changed.
- Fixes broken letters in names and texts, such as `ZoÃ«` for Zoë.
- Fixes wrong file endings. Meta often labels ordinary JPEG files as `.heic`, `.webp` or `.avif`.
- Moves message requests and empty "you are now friends" notices out of the main chat list.
- Shows a picture once when it was both a story and a post. No file is deleted.
- Checks at the end that every file from the export arrived.

## Privacy

- The app only listens on `127.0.0.1` and accepts requests from its own page.
- The app and the viewer never send your data anywhere. The viewer blocks background connections. Links inside your posts open only when you click them.
- Your export is only read, never changed.
- **The finished archive is not encrypted.** It holds private messages, login records and other people's data. Think before you share or sync the folder.

## Optional extras

| Tool | Adds |
| --- | --- |
| [FFmpeg](https://ffmpeg.org/download.html) | Preview pictures for videos |
| [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) | Reads text written on story pictures, so you can search it |

The app finds them by itself once they are installed.

## Command line

```sh
python -m pip install -r requirements.txt
python -m local_meta_export facebook-*.zip --out ~/Archives --tz Europe/Paris --ocr eng+fra
```

Run it without arguments to open the app page. `--help` lists all options.

## Limits

- End-to-end encrypted Messenger chats are often missing from the export. Messenger offers a separate download for them.
- The names in **Stored data** use the language of your account.
- You need free disk space of about 1.2 times the export size.
- Meta changes the export format from time to time. If something is missing, please open an issue. **Never attach your export.** Describe the file name and the keys inside it.

## Development

```sh
python demo/make_demo.py          # fictional exports in demo/out
python -m unittest discover tests
```

`facebook.py` and `instagram.py` read the exports into the shared shape in `model.py`. `build.py` writes the archive, and `viewer.html` displays it.

## License

[Apache 2.0](LICENSE). This project is independent and is not affiliated with Meta. Facebook and Instagram are trademarks of Meta Platforms, Inc.
