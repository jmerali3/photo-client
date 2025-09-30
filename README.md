# Photo Client Utility

This folder contains a small script that walks a directory of images and hands each file to the `photo-api` backend using the upload→job workflow that the service expects.

## Prerequisites
- Python 3.10+
- `requests` (`pip install requests`)
- Network access to the running `photo-api`
- The API key that the backend is configured to accept

## Quick Start
1. Install dependencies:
   ```bash
   pip install requests
   ```
2. Open `photo-client/main.py` and update `SOURCE_DIRECTORY`, `DEFAULT_AUTHOR`, and `DEFAULT_TITLE` to match your setup. For v1 the rest of the configuration can live in that file too.
3. Configure credentials:
   - Copy `photo-client/.env` (created by default) and update `PHOTO_API_KEY` with your real key.
   - Any variables defined in `.env` are loaded automatically before the script reads the environment.
   - You can still override with standard environment variables if you prefer.
4. Run the client:
   ```bash
   python photo-client/main.py
   ```

Each supported image (jpg, jpeg, png, webp, heic/heif) is uploaded with a presigned POST and then a `POST /jobs/from-upload` request is sent to kick off processing. Successful submissions are logged with the returned `job_id`.

## Metadata Handling
- Set `DEFAULT_AUTHOR` / `DEFAULT_TITLE` in `main.py` (or define `PHOTO_DEFAULT_AUTHOR` / `PHOTO_DEFAULT_TITLE` in `.env`) to apply the same values to every upload.
- Leave one or both empty if you do not want to send that metadata field.
- The client no longer infers metadata from filenames—everything comes from the values you set.
- Metadata is sent in the `job_metadata` field of the `/jobs/from-upload` call so it flows into the API’s database log.

## Error Handling
- Failures during upload or job creation are logged and the client moves on to the next file.
- At the end you’ll see how many jobs were successfully submitted.

## Next Steps
- Add richer metadata ingestion (e.g., reading EXIF or sidecar JSON)
- Add polling on `GET /jobs/{job_id}` if you want the client to wait for completion
- Package this script as a CLI tool with argparse/click once configuration solidifies
