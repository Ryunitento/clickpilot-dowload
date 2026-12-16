# ◉ ClickPilot

ออโต้คลิกปุ่มฟ้าใส มีทั้งเวอร์ชัน **Windows / macOS / Linux** (Python) และ **Android** (แอป .apk)
ตั้งความเร็วได้ถึง 0.01 วินาที วางปุ่มได้หลายจุด ลากตรงหรือวาดเส้นโค้งแล้วให้ลากตามซ้ำ ๆ

## ดาวน์โหลด
เปิดหน้าดาวน์โหลดของโปรเจกต์ (GitHub Pages) หรือโหลดตรงจากหน้า **Releases → ล่าสุด**
- `ClickPilot.apk` สำหรับ Android 7.0+
- `ClickPilot.exe` สำหรับ Windows

## ฟีเจอร์
- ความเร็ว 0.01 วินาที ถึงกี่วินาทีก็ได้
- ปุ่มจุดคลิกเป็นวงกลมสีฟ้าใส มีเลขกำกับ วางได้หลายจุด
- แตะ · กดค้าง · ลากตรง · **ลากตามเส้นโค้งที่วาดเอง** (ยาวเท่าไหร่ก็ได้)
- ตอนลาก จะมี **ปุ่มใสวิ่งตามไปตามเส้น** และมีตัวเลขบอกความยาวเป็น px
- Windows/macOS: สอนปุ่มลัด เริ่ม/หยุด ได้เอง (ค่าเริ่มต้น F6 / F7)
- Android: แผงลอยเล็ก ๆ ลากย้ายได้ มีปุ่มเริ่ม/หยุด และตั้งค่าความเร็วในแผง

## เวอร์ชันคอม (Python)
```bash
pip install pynput
python clickpilot.py
```
macOS ต้องอนุญาต Accessibility + Input Monitoring · Linux ต้องเป็น X11 และมี `python3-tk`

## เวอร์ชัน Android
ซอร์สอยู่ในโฟลเดอร์ `android/` (Kotlin ไม่มีไลบรารีเสริม) ใช้ Accessibility Service ในการแตะ/ลาก
1. ติดตั้ง `ClickPilot.apk`
2. เปิดแอป → กด "เปิดการตั้งค่า Accessibility" → เปิด ClickPilot
3. Android 13+ ถ้าเปิดไม่ได้: ตั้งค่า → แอป → ClickPilot → ⋮ → "อนุญาตการตั้งค่าที่ถูกจำกัด"
4. แผงลอยจะขึ้นบนหน้าจอ กด ⚙ เพื่อเพิ่ม แตะ / กดค้าง / ลากตรง / วาดเส้น แล้วกด ▶ เริ่ม
   - ลากปุ่มเพื่อย้าย · กดค้างที่ปุ่มนาน ๆ เพื่อลบ

iPhone ทำไม่ได้ เพราะ iOS ไม่อนุญาตให้แอปแตะหน้าจอแทนแอปอื่น

## ให้ GitHub สร้างไฟล์ให้เอง
ไฟล์ `.github/workflows/build.yml` จะสร้าง `.exe` และ `.apk` ทุกครั้งที่ push ขึ้น `main`
แล้วแนบเข้า Release ชื่อ `latest` อัตโนมัติ (ลิงก์ถาวร: `/releases/latest/download/ClickPilot.apk`)

เปิดหน้าดาวน์โหลด: Settings → Pages → Source: *Deploy from a branch* → Branch: `main` / โฟลเดอร์ `/docs`
แล้วหน้าเว็บจะอยู่ที่ `https://<ชื่อผู้ใช้>.github.io/<ชื่อรีโป>/`

## โครงสร้าง
```
clickpilot.py            เวอร์ชันคอม
android/                 เวอร์ชัน Android (เปิดด้วย Android Studio ได้)
docs/index.html          หน้าดาวน์โหลด
.github/workflows/       ตัวสร้าง exe + apk
```

License: MIT · โปรดใช้อย่างรับผิดชอบ อย่าใช้ในที่ที่ห้ามใช้ออโต้คลิก
