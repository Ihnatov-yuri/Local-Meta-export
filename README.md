# Local Meta export

**Turn your Facebook or Instagram data export into a private, searchable archive that opens in any browser.**

Meta lets you download everything you ever posted, but the result is a pile of ZIP files with numbered folders, broken letters and pictures without dates. This app sorts it into clean folders and builds an offline viewer with your timeline, stories, photos, messages, contacts, a photo map and statistics.

Everything runs on your own computer. No account, no upload, no AI.

![Timeline of a demo archive with a cover picture, an activity chart and posts](docs/timeline.png)

*All pictures and people in these screenshots are invented by the demo script.*

## Why leave Meta

I wrote an article about what Meta does with your data: **[Why I would quit Meta, and how to keep your photos](https://ihnatov.nl/quit-meta/)**.

- Meta earns most of its money from ads, and uses what you post and do to choose them.
- Meta uses public posts by adults to train its AI.
- Courts and regulators have fined Meta or ruled against it many times.
- You can download your data, keep it with this app, and then delete your account.

The article lists its sources.

## Download the app

| Your computer | Download |
| --- | --- |
| **macOS**, M1 or newer | [Local-Meta-export-macOS-Apple-Silicon.zip](https://github.com/Ihnatov-yuri/Local-Meta-export/releases/latest/download/Local-Meta-export-macOS-Apple-Silicon.zip) |
| **macOS**, Intel | [Local-Meta-export-macOS-Intel.zip](https://github.com/Ihnatov-yuri/Local-Meta-export/releases/latest/download/Local-Meta-export-macOS-Intel.zip) |
| **Windows** 10 or 11 | [Local-Meta-export-Windows.exe](https://github.com/Ihnatov-yuri/Local-Meta-export/releases/latest/download/Local-Meta-export-Windows.exe) |
| **Linux**, x86-64 | [Local-Meta-export-Linux.tar.gz](https://github.com/Ihnatov-yuri/Local-Meta-export/releases/latest/download/Local-Meta-export-Linux.tar.gz) |

No Python and no installation needed. All versions and checksums are on the [releases page](https://github.com/Ihnatov-yuri/Local-Meta-export/releases/latest). Not sure which Mac you have? Open the Apple menu and **About This Mac**: "Chip: Apple M..." means M1 or newer. The Intel version also runs on these Macs, a bit slower, after macOS offers to install Rosetta.

## How it works, in short

1. [Ask Meta for your data](#step-1-ask-meta-for-your-data) and wait for the message that it is ready.
2. [Download every ZIP file](#step-2-download-every-zip-file) to your Downloads folder.
3. [Start the app](#step-3-start-the-app), select all ZIP files and press **Build archive**. The app does the rest.
4. [Open your archive](#step-4-open-your-archive) in the browser.

## Step 1: Ask Meta for your data

1. Open the [export page in Accounts Center](https://accountscenter.meta.com/info_and_permissions/dl_your_info) and sign in. The way there by hand: **Settings**, **Accounts Center**, **Your information and permissions**, **Export your information**.
2. Press **Create export** and pick **one** profile: Facebook or Instagram. Want both? Make two exports.
3. Choose **Export to device**.
4. Change these settings before you start:

   | Setting | Choose | Why |
   | --- | --- | --- |
   | Information | Everything available | The archive can only show what you ask for |
   | Date range | **All time** | The preset range is often shorter |
   | Format | **JSON** | The app cannot read the HTML format |
   | Media quality | **High** | Lower settings shrink your photos |

5. Press **Start export**. Meta sends a notification or email when it is ready. This can take from minutes to several days.

Menu names change from time to time and depend on your language.

## Step 2: Download every ZIP file

Large exports come in **several ZIP files**. That is normal. Each file holds a different part of your photos and videos, and usually only one of them holds the posts and messages.

1. Go back to the same export page and open the finished export.
2. Download **every part** in the list. Meta removes the files after a few days.
3. Leave them all in your **Downloads** folder.

It then looks like this. The first part of the name is the same, only the ending differs:

```
Downloads/
  facebook-yourname-01.10.2025-Ab12Cd34.zip
  facebook-yourname-01.10.2025-Ef56Gh78.zip
  facebook-yourname-01.10.2025-Jk90Lm12.zip
  instagram-yourname-2025-10-01-Np34Qr56.zip
```

- Do **not** unpack, merge or rename the files. The app joins the parts for you.
- Safari unpacks downloads by itself. Turn this off first: **Settings**, **General**, **Open "safe" files after downloading**.
- Compare the number of files with the list on Meta's page. One missing part means missing photos.

## Step 3: Start the app

1. [Download the app](#download-the-app) for your computer.
2. Open it. The app has no paid developer certificate, so your system asks for confirmation the first time:
   - **macOS:** unpack the ZIP, move **Local Meta export** to Applications and double-click it. When macOS blocks it, press **Done**, open **System Settings**, **Privacy & Security**, scroll down and press **Open Anyway**. Allow access to the Downloads folder when asked.
   - **Windows:** double-click the file. When "Windows protected your PC" appears, press **More info** and **Run anyway**.
   - **Linux:** unpack the file and run `./Local-Meta-export` in a terminal.
3. The app has no window or Dock icon of its own. It works in a browser page, which opens after a few seconds.
4. Exports in your Downloads folder and on the Desktop are listed already. All parts of one export appear as **one entry** with the file names below it.

   Your files are not listed, or are somewhere else? Press **Choose ZIP files** and select **all parts at once**: click the first file, then hold Shift (or Command on macOS, Ctrl on Windows) and click the others.

![Start page that shows a Facebook export made of 3 ZIP files and an Instagram export](docs/start.png)

5. Check that every part is there, then press **Build archive**.
6. Keep the page open until it says **Archive ready**. Large exports take several minutes.

The app works without internet and ends by itself shortly after you close the page.

**Added a file later?** Reload the page, or select all parts again.

**No file window?** Choose **Another place** and paste the full path of every ZIP part, one per line. An unpacked export folder works too.

**Under Options** you can set the target folder and the time zone, and turn on text recognition for stories.

## Step 4: Open your archive

Press **Open archive**. The new folder, `Facebook Archive` or `Instagram Archive`, sits next to your ZIP files. Later, open `START HERE.html` inside it. Always move the folder as a whole.

Do the same again for the second export if you have both.

### If something goes wrong

| Message or problem | What to do |
| --- | --- |
| macOS or Windows blocks the app | See [step 3](#step-3-start-the-app). The apps are built by GitHub from this source code |
| The export is not in the list | Press **Choose ZIP files** and select all parts |
| "This export is in HTML format" | Request a new export and choose **JSON** |
| "The chosen ZIP may be only one part" | Choose all parts of the export together |
| "A ZIP part is probably missing" | Download the missing part, then build again |
| "Not enough free space" | Free up about 1.2 times the size of the export, or choose another folder under **Options** |
| Pictures are missing in the viewer | Open `START HERE.html` from inside its folder, not from a preview or a copy |

## What you get

| Folder | Content |
| --- | --- |
| `START HERE.html` | The offline viewer |
| `Photos`, `Videos`, `Stories` | Sorted by year, with the date in every file name |
| `Messages` | One folder per chat, with a text file and all media |
| `Contacts` | Spreadsheets of all people and of those to keep in touch with, and an address book file with the phone numbers and emails found in your chats |
| `Best photos` | Copies of your most liked pictures, without look-alikes. Instagram only, because Facebook does not export the likes you received |
| `Texts` | Posts and comments per year, story texts, friends or followers |
| `Raw data (private)` | The original JSON files and a list that maps every file to its source |

**In the viewer**

- Timeline of posts, stories and photos, with an activity chart to jump through the years
- Stories with highlights and a full-screen player
- All chats, with search inside every conversation
- [Map](#map) of your photos and stories, without any map service
- [Contacts](#contacts) with phone numbers, emails and profile links
- Photo and video grids, comments and "On this day"
- Insights: activity per year, your daily rhythm, reply speed, active chats and more
- Stored data: ads, logins, devices, searches and other records Meta kept about you

| | |
| --- | --- |
| ![Feed with photo collages](docs/feed.png) | ![Stories with highlights](docs/stories.png) |
| ![Messages](docs/messages.png) | ![Insights](docs/insights.png) |

Instagram archives get their own colours:

![Instagram archive](docs/instagram.png)

### Keep in touch

**Look at this before you delete an account.** The page lists the people you really talked with, strongest first, and shows who never gave you a phone number or email. Tick them off once you have asked.

![Keep in touch page with people who have no phone number or email](docs/keep.png)

- Strength is the number of months in which **both** of you wrote. People need at least two.
- `Contacts/Keep in touch.csv` holds the same list. The ticks are stored in your browser only.

### Map

![Map with photo stacks around the world](docs/map.png)

- Shows photos and stories with a GPS position or a tagged place. Filter by year or search for a place.
- The coastline is part of your archive. No map service learns where you have been. That is also why there are no streets or place names on it.

### Contacts

![Contacts with phone numbers, emails and links](docs/contacts.png)

| | Facebook | Instagram |
| --- | --- | --- |
| People | Friends, followed profiles and everyone you chatted with | Followers, followed accounts and everyone you chatted with |
| Profile link | Not listed by Facebook. The app works it out from posts you reacted to, and offers a name search for the rest | Exact link for followers and followed accounts, with the real name when another record has it |
| Phone numbers, emails | Found in chat messages | Found in chat messages |

- `Contacts.csv` opens in Excel, Numbers or Google Sheets.
- `Contacts with phone or email.vcf` can be imported into Apple, Google or Outlook contacts. It holds only what people wrote **themselves**. Look through it first: someone may have sent you a number that belongs to another person.
- A number counts only when it starts with `+`, `0` or an area code in brackets. This keeps card numbers, tax numbers and booking codes out, and it misses numbers written in other ways.
- Worked out Facebook links are marked in the spreadsheet. Names with a mixed picture, such as two people with one name, are left out.
- Facebook and Instagram contacts stay in separate lists, because the exports share no common ID.

**Repairs on the way**

- Puts dates, captions, camera names and GPS positions from the export back into JPEG files, and dates into MP4 files. The picture data itself is not changed.
- Fixes broken letters in names and texts, such as `ZoÃ«` for Zoë.
- Fixes wrong file endings. Meta often labels ordinary JPEG files as `.heic`, `.webp` or `.avif`.
- Sets spam aside: message requests, spam groups and strangers you never answered go to **Spam and unanswered**, and empty "you are now friends" notices get their own list. Nothing is deleted. Contacts and statistics leave them out.
- Shows a picture once when it was both a story and a post. No file is deleted.
- Checks that every file arrived, and warns when a ZIP part seems to be missing.

## Privacy

- The app only listens on `127.0.0.1` and accepts requests from its own page.
- The app and the viewer never send your data anywhere. The viewer blocks background connections. Links inside your posts open only when you click them.
- Your export is only read, never changed.
- Contacts are read from your own export only. The app looks nobody up online.
- **The finished archive is not encrypted.** It holds private messages, login records and other people's data. Think before you share or sync the folder.

## Optional extras

| Tool | Adds |
| --- | --- |
| [FFmpeg](https://ffmpeg.org/download.html) | Preview pictures for videos |
| [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) | Reads text written on story pictures, so you can search it |

The app finds them by itself once they are installed.

## Run from source

Prefer to run the code yourself? Install [Python 3.10 or newer](https://www.python.org/downloads/), [download the source](https://github.com/Ihnatov-yuri/Local-Meta-export/archive/refs/heads/main.zip) and unpack it. Then double-click `start.command` on macOS or `start.bat` on Windows, or run `./start.command` on Linux. The first start downloads one library (Pillow).

## Command line

```sh
python -m pip install -r requirements.txt
python -m local_meta_export ~/Downloads/facebook-yourname-*.zip --out ~/Archives --tz Europe/Paris --ocr eng+fra
```

Pass all parts of one export at once. Run it without arguments to open the app page. `--help` lists all options.

## Limits

- End-to-end encrypted Messenger chats are often missing from the export. Messenger offers a separate download for them.
- The names in **Stored data** use the language of your account.
- You need free disk space of about 1.2 times the export size.
- Meta changes the export format from time to time. If something is missing, please open an issue. **Never attach your export.** Describe the file name and the keys inside it.

## Development

```sh
python demo/make_demo.py          # fictional exports in demo/out
python -m unittest discover tests

python -m pip install pyinstaller tzdata
pyinstaller packaging/app.spec    # standalone app in dist
```

`facebook.py` and `instagram.py` read the exports into the shared shape in `model.py`. `build.py` writes the archive, and `viewer.html` displays it. `THIRD_PARTY.md` lists the source of the map outline. Publishing a release with a new tag such as `v0.2.0` makes GitHub build, test and publish the apps.

## License

[Apache 2.0](LICENSE). This project is independent and is not affiliated with Meta. Facebook and Instagram are trademarks of Meta Platforms, Inc.
