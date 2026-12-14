# AI SECOND SIGNAL — รายงาน Phase 01–02 (14 ธ.ค. 2569)

สถานะโดยรวม: **ยังไม่พร้อม Go-Live** — ระบบข่าว/ตรวจสอบและการ render ทดสอบได้จริงแล้ว แต่ยังรอ (1) สิทธิ์สร้าง GitHub repo (2) การยืนยัน Design/ตำแหน่ง Presenter (3) การเชื่อมบัญชี YouTube/Facebook

## 1. ทรัพยากรที่ตรวจแล้ว (ของจริง)
| รายการ | ผล |
|---|---|
| GitHub | token ของ session เป็นบัญชี `karoonaiagent3-ux` เห็น repo 4 ตัวของบัญชี karoonaiagent2–5 ยังไม่มี repo ของโปรเจกต์นี้ การสร้าง repo ใหม่ถูกระบบความปลอดภัยของ Claude บล็อก ต้องให้เจ้าของอนุมัติ |
| Make.com | เชื่อมต่อได้ (บัญชี Karoon AI Agent, timezone Asia/Bangkok) ยังไม่ใช้ เพราะ free plan จำกัด operations และไม่จำเป็น |
| Google Drive / Gmail | connector ใช้งานได้ ยังไม่มีไฟล์ของโปรเจกต์ใน Drive |
| เครือข่าย cloud ของ Claude | เปิด cisa.gov, ic3.gov, theguardian.com, theverge.com ไม่ได้ → ข่าวที่ต้องพึ่งแหล่งเหล่านี้ถูกพักไว้ |
| Brand assets | ได้รับครบ: โลโก้ badge, แบนเนอร์ FB 851×315, แบนเนอร์ YT 2560×1440, ภาพเทียบ Design A–D, คลิปตัวอย่าง 1080×1920 30fps 42.6 วิ (ไม่มีเสียง), bio FB และคำอธิบายช่อง YT |

## 2. Zero-cost feasibility (ทดสอบจริง vs ยังไม่ทดสอบ)
| ส่วน | เครื่องมือ (ฟรี) | สถานะ |
|---|---|---|
| หาข่าว + ตรวจสอบ + เขียนบท | Claude scheduled task (ใช้แผน Claude ที่มีอยู่ ไม่มีค่าใช้จ่ายเพิ่ม) | ทำมือรอบแรกสำเร็จวันนี้ ยังไม่ได้ตั้งเวลาอัตโนมัติ |
| เสียงพากย์อังกฤษ | Kokoro-82M (Apache-2.0, ใช้เชิงพาณิชย์ได้) บน CPU | ✅ ทดสอบแล้ว: เสียง 10.7 วิ ใช้เวลา 3.1 วิ |
| AI Presenter | หน้า hologram เรขาคณิตวาดด้วยโค้ด (ต้นฉบับของเรา) ปากขยับตามความดังของเสียง | ✅ render ได้ แต่ **ไม่ใช่ lip sync ระดับหน่วยเสียง** — Presenter หน้าคนสมจริงแบบ HeyGen/D-ID ไม่มีแบบฟรีที่ใช้ได้ต่อเนื่อง และโมเดล lip-sync open-source ที่ดี (เช่น Wav2Lip) ห้ามใช้เชิงพาณิชย์ |
| Render วิดีโอ | Python + ffmpeg, 1080×1920 H.264 + AAC 48kHz | ✅ คลิป 16 วิ render 45 วิ บน 4 CPU; QC อัตโนมัติ: ไม่พบ black frame/ภาพค้าง, peak −6.1 dB (ไม่ clip) |
| รันอัตโนมัติบน cloud | GitHub Actions (private repo: เครดิตฟรี $12/เดือน ≈ 2,000 นาที; ถ้าไม่มีบัตรผูกไว้ ระบบจะหยุดเอง ไม่เก็บเงิน) | ⏳ ยังไม่ทดสอบ (รอ repo) ประมาณ 15 นาที/วัน ≈ 450 นาที/เดือน |
| อัปโหลด YouTube | YouTube Data API: videos.insert ใช้ 1 unit จากโควตา 100 ครั้ง/วัน; เอกสารปัจจุบันระบุว่าโปรเจกต์ที่ยังไม่ผ่าน audit ไม่ถูกบังคับเป็น private แล้ว; มี field `containsSyntheticMedia` สำหรับ AI disclosure | ⏳ ต้องทดสอบจริงหลังเชื่อมบัญชี |
| อัปโหลด Facebook Reels | Graph API `/{page-id}/video_reels` ต้องมี pages_show_list, pages_read_engagement, pages_manage_posts; จำกัด 30 โพสต์/24 ชม.; 3–90 วิ | ⏳ ต้องทดสอบจริง |
| เพลง/เสียงประกอบ | สังเคราะห์ด้วยโค้ด (ไม่มีปัญหาลิขสิทธิ์) | ✅ ใช้ในคลิปทดสอบ |

ข้อจำกัดจริงที่ต้องรู้:
- YouTube Partner Program มีนโยบายเรื่องเนื้อหาที่ผลิตซ้ำ/mass-produced — ทุกคลิปต้องมีการวิเคราะห์และบทใหม่จริง ไม่ใช่เปลี่ยนแค่ข้อความใน template
- ถ้าตั้ง Google OAuth app เป็นโหมด Testing refresh token จะหมดอายุทุก 7 วัน — ต้องตั้งเป็น In production (จะเช็คอีกครั้งตอนเชื่อมบัญชี)

## 3. Architecture ที่เสนอ (dependency น้อยที่สุด)
```
Claude scheduled task (ทุกวัน)            GitHub repo (private)                GitHub Actions
 Scout → Fact-check → Select 3   ──commit──▶ data/content_db.json      ──trigger──▶ TTS + render + Tech QC
 Script → Editorial/Compliance QC           data/evidence/*.json                    → YouTube API + Meta API
 Daily report (Gmail, ภาษาไทย)               specs/*.json                            → บันทึก video ID / URL กลับ DB
                                            data/activity_log.jsonl                  → status.json (ไม่มี secret) → Agent Office
```
- ไม่ใช้ Make, Supabase, Cloudflare ในระยะแรก (ลดจุดพัง) — Agent Office (Phase 05) จะอ่าน status.json ที่ถูกกรองข้อมูลลับแล้ว
- Secrets (YouTube refresh token, Meta page token) เก็บใน GitHub Actions Secrets เท่านั้น

## 4. Central Content Database (สร้างแล้ว)
`data/content_db.json` + `pipeline/db.py`: ครบ 25 field ตามสเปก, Content ID รูปแบบ `AS2-YYYYMMDD-NNN`, idempotency key กันข่าว/โพสต์ซ้ำ, optimistic lock (rev) กัน agent แก้พร้อมกัน, จำกัด retry 3 ครั้ง, log ทุกการเปลี่ยนสถานะ
ทดสอบแล้ว: ✅ ข่าวที่ไม่ VERIFIED ถูกบล็อกไม่ให้เข้า SCRIPTING ✅ ใส่ข่าวซ้ำ → ระบบคืนรายการเดิม ไม่สร้างใหม่

## 5. Phase 02 — ผลคัดข่าวจริงวันนี้ (8 ข่าว, เปิดอ่านแหล่งจริงทุกลิงก์ที่นับ)
| ID | ข่าว | วันที่เกิดเหตุ | คะแนน | สถานะ |
|---|---|---|---|---|
| 003 | Google เตือน: มิจฉาชีพหลอกรักใช้ deepfake ปลอมวิดีโอคอลสด | 10 ธ.ค. 2026 | 91 | VERIFIED (ต้องอ้างว่า "Google says") → Design A |
| 002 | OpenAI เปิดตัว GPT-6.3 Astra จัดความสามารถด้าน cyber ระดับ "Critical" | 11 ธ.ค. 2026 | 82 | VERIFIED → Design B |
| 001 | ระบบสวัสดิการว่างงาน ≥17 รัฐในสหรัฐถูกโจมตี, 7 รัฐปิดเว็บ; เจ้าหน้าที่บอก AP ว่าใช้ AI | 4–10 ธ.ค. 2026 | 78 | VERIFIED (ข้อกล่าวว่าใช้ AI = คำกล่าวอ้างจากแหล่งไม่เปิดชื่อ) → Design C |
| 004 | CISA เตือน agentic hacking frameworks + FBI Countershift | 30 พ.ย.–3 ธ.ค. | 68 | พัก: เปิด cisa.gov ไม่ได้ |
| 005 | UK: รายงาน AI scam เพิ่ม 87% | ข้อมูลน่าจะเป็นปี 2025 | 68 | พัก: มาจาก press release เดียว + เสี่ยงเป็นข้อมูลเก่า |
| 006 | Deepfake Martin Lewis เรื่องค่า TV licence | 9 ธ.ค. | 64 | พัก: เปิดได้ 1 แหล่ง, มีข่าวเก่าปี 2023 ปนเยอะ |
| 007 | ภาพ AI ปลอมหมายจับ ICC ส.ว. Bong Go | 3 ธ.ค. | 50 | ยังไม่ตรวจ |
| 008 | Anthropic ห้าม Claude ช่วยถอดรหัส cryptography | 8 ธ.ค. | 48 | ยังไม่ตรวจ |

รายละเอียดแหล่งข่าวทุกข่าวอยู่ใน `data/evidence/AS2-20261214-00N.json`
Evergreen Content Bank: 30 หัวข้อใน `data/evergreen_bank.json` (ยังไม่ผ่านการตรวจ 3 แหล่ง — จะตรวจทีละหัวข้อก่อนใช้)

## 6. สิ่งที่เจ้าของต้องทำ/อนุญาต (รวมครั้งเดียว)
1. **อนุมัติสร้าง GitHub repo `ai-second-signal` (private)** และบอกว่าใช้บัญชี GitHub ไหน
2. **เลือก Design อ้างอิง**: ในภาพ A–D Presenter อยู่มุมล่างซ้ายและเป็นคนละตัวในแต่ละแบบ แต่กฎกำหนดให้อยู่กลางจอและเป็นตัวเดียวกันทุกคลิป
3. **ลิงก์ช่อง**: URL ช่อง YouTube และ URL เพจ Facebook (เพื่อทำ bio ลิงก์ถึงกัน)
4. **YouTube**: สร้าง Google Cloud project (ฟรี, ไม่ต้องผูกบัตร) → เปิด YouTube Data API v3 + YouTube Analytics API → OAuth consent screen ตั้งเป็น External/In production → OAuth client (Desktop) → ล็อกอินอนุญาตครั้งเดียวด้วยบัญชีเจ้าของช่อง (ผมจะเตรียมขั้นตอนทีละคลิกให้)
5. **Facebook**: ต้องเป็น Facebook **Page** (Reels API ไม่รองรับโปรไฟล์ส่วนตัว) → สร้าง Meta developer app (ฟรี) → ขอ Page access token แบบ long-lived ที่มี pages_show_list, pages_read_engagement, pages_manage_posts, read_insights
6. ใส่ token ทั้งสองใน GitHub Actions Secrets (ไม่ส่งในแชต)
7. อนุญาตอีเมลรายงานรายวันไปที่ Gmail ของคุณ

## 7. ข้อความ Bio แบบลิงก์ถึงกัน (รอ URL จริง)
**Facebook Page intro (≤101 ตัวอักษร):**
`AI News • Cyber Threats • Digital Safety. See Beyond the Headlines. Shorts: youtube.com/@<handle>`
**Facebook Page → Links:** ใส่ลิงก์ช่อง YouTube
**YouTube channel → Links:** `Facebook` → URL เพจ
**ท้าย YouTube channel description เพิ่ม:** `Follow us on Facebook: <page URL>`
**ท้ายทุกคำอธิบายคลิป YT:** `Also on Facebook: <page URL>` / **ท้ายทุก caption FB:** `Watch more on YouTube: <channel URL>`

## 8. ขั้นต่อไป
Phase 03 (หลังได้ข้อ 1–2): ล็อก Presenter Master + Template A–D ตาม design ที่เลือก → เขียนบท 3 ข่าววันนี้ → render จริง 1 คลิป → QC → ส่งให้ดู
