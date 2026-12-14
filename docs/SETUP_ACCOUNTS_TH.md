# เชื่อมบัญชี YouTube + Facebook (ทำครั้งเดียว ไม่มีค่าใช้จ่าย)

> ห้ามส่ง token หรือรหัสผ่านในแชตเด็ดขาด ให้ใส่ใน GitHub Secrets เท่านั้น (ขั้นตอน C)

## A. YouTube (ใช้เวลาประมาณ 10 นาที)
1. เข้า https://console.cloud.google.com ด้วยบัญชี Google ที่เป็นเจ้าของช่อง แล้วสร้าง Project ใหม่ชื่อ `ai-second-signal` (ไม่ต้องผูกบัตร และไม่ต้องเปิด billing)
2. ไปที่ APIs & Services → Library แล้วกด Enable 2 ตัว: **YouTube Data API v3** และ **YouTube Analytics API**
3. ไปที่ OAuth consent screen แล้วตั้งค่าดังนี้
   - User type เลือก **External**
   - กรอกชื่อแอปและอีเมล
   - ที่ Scopes เพิ่ม `youtube.upload` และ `yt-analytics.readonly`
   - ที่ Test users ใส่อีเมลของคุณ
   - สุดท้ายกด **Publish app** ให้สถานะเป็น In production (ถ้าค้างไว้ที่ Testing, token จะหมดอายุทุก 7 วัน)
4. ไปที่ Credentials → Create credentials → OAuth client ID เลือกประเภท **Web application** ที่ Authorized redirect URIs ใส่ `https://developers.google.com/oauthplayground` แล้วจด Client ID และ Client secret ไว้
5. ขอ refresh token ด้วยตัวเอง (ไม่ต้องส่งให้ใคร):
   - เปิด https://developers.google.com/oauthplayground แล้วกดรูปเฟือง (มุมขวาบน)
   - ติ๊ก **Use your own OAuth credentials** แล้วใส่ Client ID และ Client secret จากขั้น 4
   - ช่อง Step 1 ด้านซ้าย พิมพ์ `https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/yt-analytics.readonly https://www.googleapis.com/auth/youtube.readonly` แล้วกด Authorize APIs
   - ล็อกอินด้วยบัญชีเจ้าของช่อง ถ้าขึ้นเตือนว่า "Google hasn't verified this app" ให้กด Advanced → Continue ได้เลย เพราะเป็นแอปของคุณเองที่ใช้กับช่องของคุณเอง
   - Step 2 กด **Exchange authorization code for tokens** จะได้ค่า **Refresh token** มา

## B. Facebook Page (ใช้เวลาประมาณ 15 นาที)
1. ต้องเป็น **Facebook Page** เท่านั้น (Reels API โพสต์ลงโปรไฟล์ส่วนตัวไม่ได้) และบัญชีของคุณต้องเป็น Admin ของเพจ
2. เข้า https://developers.facebook.com → My Apps → Create App เลือก use case **Manage everything on your Page** (ไม่มีค่าใช้จ่าย) แล้วปล่อยแอปไว้ในโหมด Development ได้ เพราะคุณเป็น Admin ของแอปเอง
3. เปิด Graph API Explorer แล้วทำตามนี้
   - เลือกแอปที่เพิ่งสร้าง
   - กด Get User Access Token แล้วติ๊กสิทธิ์ `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `read_insights`
4. ใน Explorer เรียก `me/accounts` เพื่อดูค่า `id` ของเพจ (ใช้เป็น FB_PAGE_ID) แล้วทำตามนี้
   - นำ user token ไปแปลงเป็น long-lived token ใน Access Token Debugger (กด Extend Access Token)
   - เรียก `me/accounts` อีกครั้งด้วย long-lived token จะได้ Page token ที่ไม่หมดอายุ (ใช้เป็น FB_PAGE_TOKEN)

## C. ใส่ค่าใน GitHub Secrets
ไปที่ https://github.com/karoonaiagent3-ux/ai-second-signal/settings/secrets/actions แล้วกด New repository secret ทีละตัว:
| ชื่อ | ค่า |
|---|---|
| `YT_CLIENT_ID` | จาก A4 |
| `YT_CLIENT_SECRET` | จาก A4 |
| `YT_REFRESH_TOKEN` | จาก A5 |
| `FB_PAGE_ID` | จาก B4 |
| `FB_PAGE_TOKEN` | จาก B4 |

## D. หลังใส่ Secrets ครบ ผมจะทดสอบดังนี้ (ยังไม่มีอะไรขึ้นแบบ public)
1. อัปโหลด YouTube แบบ **Private** 1 คลิป แล้วตรวจว่าขึ้นจริง
2. อัปโหลด Facebook แบบ **Draft** 1 คลิป แล้วตรวจว่าขึ้นจริง
3. รายงานผลทดสอบให้คุณ แล้วขออนุมัติ Go-Live ครั้งเดียว
