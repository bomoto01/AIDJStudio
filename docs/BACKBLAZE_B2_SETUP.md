# Hướng Dẫn Cấu Hình Backblaze B2 — AI DJ STUDIO

1. Tạo Bucket **Private** trên Backblaze B2 (ví dụ: `aidjstudio-media-2026`).
2. Tạo Application Key chỉ cấp quyền cho bucket đó (`Read and Write`).
3. Ghi nhận:
   - `S3_ENDPOINT_URL` (ví dụ: `https://s3.us-east-005.backblazeb2.com`)
   - `S3_REGION` (ví dụ: `us-east-005`)
   - `S3_ACCESS_KEY_ID` (`keyID`)
   - `S3_SECRET_ACCESS_KEY` (`applicationKey`)
   - `S3_BUCKET_NAME`
4. Cấu hình trong `backend/.env` (không commit file `.env` lên Git):
   ```env
   STORAGE_PROVIDER=b2
   S3_ENDPOINT_URL=https://s3.us-east-005.backblazeb2.com
   S3_REGION=us-east-005
   S3_ACCESS_KEY_ID=<your-key-id>
   S3_SECRET_ACCESS_KEY=<your-application-key>
   S3_BUCKET_NAME=<your-bucket-name>
   ```
5. Nếu muốn chạy local không cần cloud, đặt `STORAGE_PROVIDER=local`.
