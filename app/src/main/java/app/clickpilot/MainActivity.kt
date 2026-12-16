package app.clickpilot

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.provider.Settings
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

class MainActivity : Activity() {

    private lateinit var status: TextView
    private lateinit var fInterval: EditText
    private lateinit var fRepeat: EditText
    private lateinit var fHold: EditText
    private lateinit var fDrag: EditText
    private lateinit var fPath: EditText
    private var d = 1f

    private fun dp(v: Int) = (v * d).toInt()

    private fun text(s: String, size: Float, color: String, bold: Boolean = false) = TextView(this).apply {
        text = s
        textSize = size
        setTextColor(Color.parseColor(color))
        if (bold) setTypeface(typeface, android.graphics.Typeface.BOLD)
        setPadding(0, dp(4), 0, dp(4))
    }

    private fun button(s: String, bg: String, fg: String, onClick: () -> Unit) = TextView(this).apply {
        text = s
        textSize = 15f
        gravity = Gravity.CENTER
        setTextColor(Color.parseColor(fg))
        setTypeface(typeface, android.graphics.Typeface.BOLD)
        background = GradientDrawable().apply {
            setColor(Color.parseColor(bg))
            cornerRadius = dp(14).toFloat()
        }
        setPadding(dp(14), dp(13), dp(14), dp(13))
        setOnClickListener { onClick() }
    }

    private fun field(root: LinearLayout, title: String, value: String): EditText {
        root.addView(text(title, 12f, "#8fb4d6"))
        val e = EditText(this)
        e.setText(value)
        e.inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL
        e.setTextColor(Color.WHITE)
        e.setSingleLine()
        e.background = GradientDrawable().apply {
            setColor(Color.parseColor("#12304d"))
            cornerRadius = dp(10).toFloat()
        }
        e.setPadding(dp(12), dp(10), dp(12), dp(10))
        root.addView(e, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        return e
    }

    private fun gap(root: LinearLayout, h: Int) {
        root.addView(View(this), LinearLayout.LayoutParams(1, dp(h)))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        d = resources.displayMetrics.density

        val root = LinearLayout(this)
        root.orientation = LinearLayout.VERTICAL
        root.setPadding(dp(20), dp(32), dp(20), dp(32))
        val scroll = ScrollView(this)
        scroll.setBackgroundColor(Color.parseColor("#06121f"))
        scroll.addView(root)
        setContentView(scroll)

        root.addView(text("◉ ClickPilot", 26f, "#7dd3fc", true))
        root.addView(text("ออโต้คลิก แตะ กดค้าง ลาก และลากตามเส้นโค้ง", 14f, "#e0f2fe"))
        gap(root, 12)

        status = text("", 14f, "#fbbf24", true)
        root.addView(status)
        gap(root, 8)

        root.addView(text("วิธีเปิดใช้งาน", 16f, "#e0f2fe", true))
        root.addView(text(
            "1) กดปุ่ม \"เปิดการตั้งค่า Accessibility\" ด้านล่าง แล้วเลือก ClickPilot → เปิดใช้งาน\n" +
                "2) ถ้าเปิดไม่ได้ (ปุ่มเป็นสีเทา / มีข้อความว่า \"การตั้งค่าที่ถูกจำกัด\"): ไปที่ ตั้งค่า → แอป → ClickPilot → จุดสามจุดมุมขวาบน → \"อนุญาตการตั้งค่าที่ถูกจำกัด\" แล้วกลับไปเปิดใหม่\n" +
                "3) เมื่อเปิดแล้ว จะมีแผงลอยขึ้นบนหน้าจอ กด ⚙ เพื่อเพิ่มปุ่ม แล้วกด ▶ เริ่ม",
            13f, "#b9d4ec"
        ))
        gap(root, 10)
        root.addView(button("เปิดการตั้งค่า Accessibility", "#7dd3fc", "#0c4a6e") {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        })
        gap(root, 8)
        root.addView(button("แสดงแผงควบคุมลอย", "#12304d", "#e0f2fe") {
            val s = ClickService.instance
            if (s == null) {
                Toast.makeText(this, "ยังไม่ได้เปิด Accessibility", Toast.LENGTH_LONG).show()
            } else {
                s.showPanel()
                Toast.makeText(this, "แผงลอยอยู่บนหน้าจอแล้ว", Toast.LENGTH_SHORT).show()
            }
        })
        gap(root, 22)

        root.addView(text("ตั้งค่าละเอียด", 16f, "#e0f2fe", true))
        fInterval = field(root, "ความถี่: ห่างกันกี่วินาที (ต่ำสุด 0.01 ใส่เท่าไหร่ก็ได้)", fmt(Prefs.interval(this)))
        fRepeat = field(root, "จำนวนรอบ (0 = ไม่จำกัด)", Prefs.repeat(this).toString())
        fHold = field(root, "เวลากดค้าง (วินาที)", fmt(Prefs.hold(this)))
        fDrag = field(root, "เวลาลากตรง (วินาที)", fmt(Prefs.drag(this)))
        fPath = field(root, "เวลาลากตามเส้นโค้ง (วินาที, 0 = อัตโนมัติตามความยาวเส้น)", fmt(Prefs.path(this)))
        gap(root, 12)
        root.addView(button("บันทึกการตั้งค่า", "#34d399", "#06121f") { save() })
        gap(root, 14)
        root.addView(text(
            "หมายเหตุ: ความเร็วจริงขึ้นกับเครื่องและแอปปลายทาง เครื่องส่วนใหญ่รับการแตะถี่ ๆ ได้ไม่เกินราว 20–50 ครั้ง/วินาที",
            11.5f, "#8fb4d6"
        ))
    }

    override fun onResume() {
        super.onResume()
        refresh()
    }

    private fun refresh() {
        if (ClickService.instance != null) {
            status.text = "✓ เปิดใช้งานแล้ว — ดูแผงลอยบนหน้าจอ"
            status.setTextColor(Color.parseColor("#34d399"))
        } else {
            status.text = "ยังไม่ได้เปิด Accessibility"
            status.setTextColor(Color.parseColor("#fbbf24"))
        }
    }

    private fun fmt(v: Double): String = if (v == Math.floor(v)) v.toInt().toString() else v.toString()

    private fun num(e: EditText, def: Double): Double = e.text.toString().replace(",", ".").toDoubleOrNull() ?: def

    private fun save() {
        Prefs.setInterval(this, num(fInterval, 0.1))
        Prefs.setRepeat(this, num(fRepeat, 0.0))
        Prefs.setHold(this, num(fHold, 0.5))
        Prefs.setDrag(this, num(fDrag, 0.3))
        Prefs.setPath(this, num(fPath, 0.0))
        Toast.makeText(this, "บันทึกแล้ว", Toast.LENGTH_SHORT).show()
    }
}
