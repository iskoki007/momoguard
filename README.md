# MomoGuard

ระบบตรวจจับไฟและควันแบบเวลาจริงด้วย YOLOv8n บน Raspberry Pi แจ้งเตือนผ่าน LINE พร้อมเว็บแดชบอร์ด

โค้ดประกอบวิทยานิพนธ์ระดับปริญญาตรี เรื่อง "การพัฒนาระบบตรวจจับไฟและควันแบบเวลาจริงโดยใช้ YOLO ร่วมกับแอปพลิเคชัน LINE" ภาควิชาทรัพยากรธรรมชาติและสิ่งแวดล้อม มหาวิทยาลัยนเรศวร (2569)

## การทำงานของระบบ

1. อ่านภาพจากกล้อง USB Webcam ที่ 640×480 พิกเซล
2. ตรวจจับเปลวไฟ (Fire) และควัน (Smoke) ด้วยแบบจำลอง YOLOv8n (`best.onnx`) ผ่าน ONNX Runtime
3. เมื่อพบวัตถุอย่างน้อย 1 ใน 3 เฟรมล่าสุด (ค่าความเชื่อมั่นตั้งแต่ 0.18) จะบันทึกภาพหลักฐาน อัปโหลดขึ้น Cloudinary และส่งข้อความแจ้งเตือนผ่าน LINE พร้อมระดับความเสี่ยง (เว้นช่วง 20 วินาทีระหว่างการแจ้งเตือน)
4. บันทึกเหตุการณ์ลงฐานข้อมูล SQLite และแสดงผลบนเว็บแดชบอร์ด

## ไฟล์ในระบบ

| ไฟล์ | หน้าที่ |
|---|---|
| `main_service.py` | เริ่มต้นระบบ และส่งข้อความแจ้งสถานะเมื่อเปิดหรือปิดระบบ |
| `main.py` | โปรแกรมหลัก โหลดแบบจำลอง อ่านภาพจากกล้อง ตรวจจับ ตัดสินใจแจ้งเตือน และแสดงภาพสด (พอร์ต 5002) |
| `camera.py`, `camera_service.py` | จัดการกล้องและบริการภาพสด |
| `line_notify.py` | สร้างและส่งข้อความแจ้งเตือนผ่าน LINE Messaging API |
| `line_bot.py` | LINE Bot รับคำสั่งจากผู้ใช้ผ่าน Webhook (พอร์ต 5000) |
| `line_webhook.py` | Webhook อีกรูปแบบสำหรับตอบคำสั่งผู้ใช้ |
| `cloudinary_upload.py` | อัปโหลดภาพหลักฐานขึ้น Cloudinary |
| `database.py`, `recover_database.py` | สร้าง บันทึก เรียกดู และกู้คืนตาราง `fire_events` ในฐานข้อมูล SQLite |
| `history.py`, `templates/history.html` | เว็บแดชบอร์ดประวัติและสถิติการตรวจจับ (พอร์ต 5001) |
| `best.onnx` | แบบจำลองตรวจจับไฟและควันที่ฝึกแล้ว |
| `config.example.py` | ตัวอย่างไฟล์ตั้งค่า |

## การติดตั้งบน Raspberry Pi

```bash
mkdir ~/momoguard && cd ~/momoguard
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp config.example.py config.py   # แล้วแก้ค่าใน config.py
```

## การเปิดใช้งาน

เปิดหน้าต่าง Terminal 4 หน้าต่าง (เปิดใช้งาน venv ทุกหน้าต่าง) แล้วรันหน้าต่างละ 1 คำสั่ง

```bash
python3 main_service.py   # ตรวจจับ แจ้งเตือน และภาพสด (พอร์ต 5002)
python3 line_bot.py       # LINE Bot (พอร์ต 5000)
python3 history.py        # เว็บแดชบอร์ด (พอร์ต 5001)
ngrok http 5000           # เปิดช่องทาง HTTPS ให้ LINE ส่ง Webhook มาถึง
```

นำ URL ที่ ngrok แสดงไปกรอกในช่อง Webhook URL ของ LINE Developers Console โดยต่อท้ายด้วย `/callback`
