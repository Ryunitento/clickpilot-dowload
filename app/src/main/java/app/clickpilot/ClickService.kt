package app.clickpilot

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.animation.ValueAnimator
import android.content.Intent
import android.graphics.Color
import android.graphics.Path
import android.graphics.PathMeasure
import android.graphics.PixelFormat
import android.graphics.PointF
import android.graphics.drawable.GradientDrawable
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.view.animation.LinearInterpolator
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView
import android.widget.Toast
import java.util.Locale
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.ln
import kotlin.math.pow
import kotlin.math.roundToInt

/**
 * ClickPilot: บริการ Accessibility ที่วางปุ่มลอยบนหน้าจอ
 * แล้วสั่งแตะ / กดค้าง / ลาก ตามปุ่มที่วางไว้
 */
class ClickService : AccessibilityService() {

    companion object {
        var instance: ClickService? = null
    }

    private lateinit var wm: WindowManager
    private val handler = Handler(Looper.getMainLooper())
    private var density = 1f

    private val items = ArrayList<Item>()
    private var canvas: OverlayCanvas? = null
    private var drawView: DrawView? = null

    private var panel: View? = null
    private var panelLp: WindowManager.LayoutParams? = null
    private var startBtn: TextView? = null
    private var countTv: TextView? = null
    private var speedTv: TextView? = null
    private var seek: SeekBar? = null
    private var more: View? = null

    private var running = false
    private var idx = 0
    private var count = 0
    private var followAnim: ValueAnimator? = null

    // ───────────── วงจรชีวิตของบริการ ─────────────
    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        wm = getSystemService(WINDOW_SERVICE) as WindowManager
        density = resources.displayMetrics.density
        if (canvas == null) {
            val cv = OverlayCanvas(this) { items }
            canvas = cv
            wm.addView(cv, overlayParams(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT, false))
        }
        showPanel()
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {}
    override fun onInterrupt() {}

    override fun onUnbind(intent: Intent?): Boolean {
        stopRun()
        for (item in ArrayList(items)) removeItem(item)
        safeRemove(drawView)
        safeRemove(panel)
        safeRemove(canvas)
        drawView = null
        panel = null
        canvas = null
        instance = null
        return super.onUnbind(intent)
    }

    // ───────────── ตัวช่วยเรื่องหน้าต่างลอย ─────────────
    private fun dp(v: Int) = (v * density).toInt()

    private fun overlayParams(w: Int, h: Int, touchable: Boolean): WindowManager.LayoutParams {
        var flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
            WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL or
            WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
            WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS
        if (!touchable) flags = flags or WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
        val p = WindowManager.LayoutParams(
            w, h,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            flags,
            PixelFormat.TRANSLUCENT
        )
        p.gravity = Gravity.TOP or Gravity.START
        return p
    }

    private fun safeRemove(v: View?) {
        if (v == null) return
        try {
            wm.removeView(v)
        } catch (e: Exception) {
        }
    }

    private fun rounded(color: Int, r: Int) = GradientDrawable().apply {
        setColor(color)
        cornerRadius = dp(r).toFloat()
    }

    private fun label(text: String, size: Float, color: String) = TextView(this).apply {
        this.text = text
        textSize = size
        setTextColor(Color.parseColor(color))
    }

    private fun pill(text: String, bg: String, fg: String, onClick: () -> Unit): TextView = TextView(this).apply {
        this.text = text
        textSize = 13f
        setTextColor(Color.parseColor(fg))
        gravity = Gravity.CENTER
        background = rounded(Color.parseColor(bg), 12)
        setPadding(dp(10), dp(9), dp(10), dp(9))
        setOnClickListener { onClick() }
    }

    private fun row(vararg views: View): LinearLayout {
        val r = LinearLayout(this)
        r.orientation = LinearLayout.HORIZONTAL
        for (v in views) {
            val lp = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
            lp.setMargins(dp(3), dp(3), dp(3), dp(3))
            r.addView(v, lp)
        }
        return r
    }

    // ───────────── ปุ่มวงกลมที่ลากย้ายได้ ─────────────
    private fun makeHandle(
        cx: Float, cy: Float, kind: String,
        onMove: (Float, Float) -> Unit, onLong: () -> Unit
    ): Pair<Handle, WindowManager.LayoutParams> {
        val size = dp(56)
        val h = Handle(this)
        h.kind = kind
        val p = overlayParams(size, size, true)
        p.x = (cx - size / 2f).toInt()
        p.y = (cy - size / 2f).toInt()
        var downX = 0f
        var downY = 0f
        var startX = 0
        var startY = 0
        var moved = false
        var downAt = 0L
        h.setOnTouchListener { v, e ->
            when (e.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    downX = e.rawX
                    downY = e.rawY
                    startX = p.x
                    startY = p.y
                    moved = false
                    downAt = e.eventTime
                }
                MotionEvent.ACTION_MOVE -> {
                    val mx = e.rawX - downX
                    val my = e.rawY - downY
                    if (abs(mx) + abs(my) > 8 * density) moved = true
                    if (moved) {
                        p.x = startX + mx.toInt()
                        p.y = startY + my.toInt()
                        try {
                            wm.updateViewLayout(v, p)
                        } catch (ex: Exception) {
                        }
                        onMove(p.x + size / 2f, p.y + size / 2f)
                    }
                }
                MotionEvent.ACTION_UP -> {
                    if (!moved && e.eventTime - downAt > 700) onLong()
                }
            }
            true
        }
        wm.addView(h, p)
        return Pair(h, p)
    }

    fun addTap(hold: Boolean) {
        if (running) return
        val n = items.size % 6
        val dm = resources.displayMetrics
        val item = TapItem(dm.widthPixels / 2f + dp(28) * n, dm.heightPixels / 2f + dp(36) * n, hold)
        val (h, p) = makeHandle(
            item.x, item.y, if (hold) "hold" else "tap",
            { x, y -> item.x = x; item.y = y },
            { removeItem(item) }
        )
        item.handle = h
        item.lp = p
        items.add(item)
        refreshLabels()
    }

    fun addDrag() {
        if (running) return
        val dm = resources.displayMetrics
        val cx = dm.widthPixels / 2f
        val cy = dm.heightPixels / 2f
        val d = DragItem(cx - dp(110), cy, cx + dp(110), cy)
        val (a, pa) = makeHandle(
            d.x1, d.y1, "tap",
            { x, y -> d.x1 = x; d.y1 = y; canvas?.invalidate() },
            { removeItem(d) }
        )
        val (b, pb) = makeHandle(
            d.x2, d.y2, "end",
            { x, y -> d.x2 = x; d.y2 = y; canvas?.invalidate() },
            { removeItem(d) }
        )
        d.hA = a
        d.lpA = pa
        d.hB = b
        d.lpB = pb
        items.add(d)
        refreshLabels()
    }

    private fun startDraw() {
        if (running || drawView != null) return
        val v = DrawView(this) { pts ->
            handler.post {
                safeRemove(drawView)
                drawView = null
                if (pts != null) {
                    items.add(PathItem(pts))
                    refreshLabels()
                }
                canvas?.invalidate()
            }
        }
        drawView = v
        wm.addView(v, overlayParams(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT, true))
    }

    private fun removeItem(item: Item) {
        when (item) {
            is TapItem -> safeRemove(item.handle)
            is DragItem -> {
                safeRemove(item.hA)
                safeRemove(item.hB)
            }
            else -> {}
        }
        items.remove(item)
        refreshLabels()
    }

    private fun undo() {
        if (running || items.isEmpty()) return
        removeItem(items.last())
    }

    private fun clearAll() {
        if (running) return
        for (item in ArrayList(items)) removeItem(item)
    }

    private fun refreshLabels() {
        items.forEachIndexed { i, item ->
            when (item) {
                is TapItem -> item.handle?.label = (i + 1).toString()
                is DragItem -> {
                    item.hA?.label = (i + 1).toString()
                    item.hB?.label = "▶"
                }
                else -> {}
            }
        }
        canvas?.invalidate()
    }

    private fun setTouchable(t: Boolean) {
        fun upd(v: View?, p: WindowManager.LayoutParams?) {
            if (v == null || p == null) return
            p.flags = if (t) p.flags and WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE.inv()
            else p.flags or WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
            try {
                wm.updateViewLayout(v, p)
            } catch (e: Exception) {
            }
        }
        for (item in items) {
            when (item) {
                is TapItem -> upd(item.handle, item.lp)
                is DragItem -> {
                    upd(item.hA, item.lpA)
                    upd(item.hB, item.lpB)
                }
                else -> {}
            }
        }
    }

    // ───────────── แผงควบคุมลอย ─────────────
    private fun intervalFromProgress(p: Int): Double {
        val t = 0.01 * 1000.0.pow(p / 1000.0)
        return if (t < 1) (t * 100).roundToInt() / 100.0 else (t * 10).roundToInt() / 10.0
    }

    private fun progressFromInterval(t: Double): Int =
        (ln(t.coerceIn(0.01, 10.0) / 0.01) / ln(1000.0) * 1000).roundToInt()

    private fun speedText(t: Double): String {
        val cps = 1.0 / t
        val tt = if (t < 1) String.format(Locale.US, "%.2f", t) else String.format(Locale.US, "%.1f", t)
        val cc = if (cps >= 1) String.format(Locale.US, "%.1f", cps) + " ครั้ง/วินาที" else "ช้ากว่า 1 ครั้ง/วินาที"
        return "ความเร็ว: ทุก $tt วินาที  (≈ $cc)"
    }

    fun showPanel() {
        if (panel != null || !::wm.isInitialized) return

        val root = LinearLayout(this)
        root.orientation = LinearLayout.VERTICAL
        root.background = rounded(Color.parseColor("#EE1B1F29"), 18)
        root.setPadding(dp(10), dp(8), dp(10), dp(10))

        // แถวบน: ที่จับลาก / เริ่ม-หยุด / จำนวน / ตั้งค่า / ซ่อน
        val top = LinearLayout(this)
        top.orientation = LinearLayout.HORIZONTAL
        top.gravity = Gravity.CENTER_VERTICAL

        val grip = label("≡", 22f, "#8890a4")
        grip.setPadding(dp(4), 0, dp(10), 0)
        top.addView(grip)

        val sb = pill("▶  เริ่ม", "#34d399", "#0b0d12") { toggleRun() }
        startBtn = sb
        top.addView(sb)

        val ct = label("พร้อม", 12f, "#8890a4")
        ct.setPadding(dp(10), 0, dp(6), 0)
        countTv = ct
        top.addView(ct, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))

        val gear = label("⚙", 20f, "#e8eaf0")
        gear.setPadding(dp(8), 0, dp(8), 0)
        top.addView(gear)
        val hide = label("✕", 17f, "#fb5b7a")
        hide.setPadding(dp(8), 0, dp(2), 0)
        top.addView(hide)
        root.addView(top)

        // ส่วนตั้งค่า (ซ่อน/แสดงด้วย ⚙)
        val mo = LinearLayout(this)
        mo.orientation = LinearLayout.VERTICAL
        mo.visibility = View.GONE
        mo.minimumWidth = dp(270)
        more = mo

        val st = label(speedText(Prefs.interval(this)), 12f, "#e8eaf0")
        st.setPadding(0, dp(8), 0, dp(2))
        speedTv = st
        mo.addView(st)

        val sk = SeekBar(this)
        sk.max = 1000
        sk.progress = progressFromInterval(Prefs.interval(this))
        sk.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(s: SeekBar?, p: Int, fromUser: Boolean) {
                if (!fromUser) return
                val t = intervalFromProgress(p)
                Prefs.setInterval(this@ClickService, t)
                speedTv?.text = speedText(t)
            }

            override fun onStartTrackingTouch(s: SeekBar?) {}
            override fun onStopTrackingTouch(s: SeekBar?) {}
        })
        seek = sk
        mo.addView(sk)

        val chips = ArrayList<View>()
        for (v in doubleArrayOf(0.01, 0.05, 0.1, 0.5, 1.0)) {
            chips.add(pill(v.toString(), "#252a36", "#e8eaf0") {
                Prefs.setInterval(this, v)
                seek?.progress = progressFromInterval(v)
                speedTv?.text = speedText(v)
            })
        }
        mo.addView(row(*chips.toTypedArray()))

        mo.addView(row(
            pill("＋ แตะ", "#7dd3fc", "#0c4a6e") { addTap(false) },
            pill("＋ กดค้าง", "#7dd3fc", "#0c4a6e") { addTap(true) }
        ))
        mo.addView(row(
            pill("＋ ลากตรง", "#7dd3fc", "#0c4a6e") { addDrag() },
            pill("〰 วาดเส้น", "#7dd3fc", "#0c4a6e") { startDraw() }
        ))
        mo.addView(row(
            pill("↶ ลบล่าสุด", "#252a36", "#e8eaf0") { undo() },
            pill("ลบทั้งหมด", "#252a36", "#fb5b7a") { clearAll() }
        ))
        val hint = label("ลากปุ่มเพื่อย้าย • กดค้างที่ปุ่มนาน ๆ เพื่อลบ\nตั้งค่าละเอียด (วินาทีมากกว่า 10, จำนวนรอบ) ในแอป ClickPilot", 10.5f, "#8890a4")
        hint.setPadding(dp(4), dp(6), dp(4), 0)
        mo.addView(hint)
        root.addView(mo)

        val p = overlayParams(WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT, true)
        p.x = dp(12)
        p.y = dp(110)
        panelLp = p

        var gx = 0f
        var gy = 0f
        var sx = 0
        var sy = 0
        grip.setOnTouchListener { _, e ->
            when (e.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    gx = e.rawX
                    gy = e.rawY
                    sx = p.x
                    sy = p.y
                }
                MotionEvent.ACTION_MOVE -> {
                    p.x = sx + (e.rawX - gx).toInt()
                    p.y = sy + (e.rawY - gy).toInt()
                    try {
                        wm.updateViewLayout(root, p)
                    } catch (ex: Exception) {
                    }
                }
            }
            true
        }
        gear.setOnClickListener {
            mo.visibility = if (mo.visibility == View.GONE) View.VISIBLE else View.GONE
            try {
                wm.updateViewLayout(root, p)
            } catch (ex: Exception) {
            }
        }
        hide.setOnClickListener {
            stopRun()
            Toast.makeText(this, "เปิดแผงอีกครั้งได้จากแอป ClickPilot", Toast.LENGTH_LONG).show()
            safeRemove(panel)
            panel = null
        }

        panel = root
        wm.addView(root, p)
    }

    private fun updatePanel() {
        val b = startBtn ?: return
        if (running) {
            b.text = "■  หยุด"
            b.background = rounded(Color.parseColor("#fb5b7a"), 12)
            b.setTextColor(Color.WHITE)
        } else {
            b.text = "▶  เริ่ม"
            b.background = rounded(Color.parseColor("#34d399"), 12)
            b.setTextColor(Color.parseColor("#0b0d12"))
        }
    }

    // ───────────── เริ่ม / หยุด ─────────────
    private fun toggleRun() {
        if (running) stopRun() else startRun()
    }

    private fun startRun() {
        if (running) return
        if (items.isEmpty()) {
            Toast.makeText(this, "เพิ่มปุ่มก่อน (เปิด ⚙ แล้วกด ＋)", Toast.LENGTH_SHORT).show()
            return
        }
        running = true
        idx = 0
        count = 0
        setTouchable(false)
        updatePanel()
        countTv?.text = "กำลังทำงาน"
        handler.post { step() }
    }

    private fun stopRun() {
        val was = running
        running = false
        handler.removeCallbacksAndMessages(null)
        followAnim?.cancel()
        canvas?.follower = null
        canvas?.invalidate()
        if (was) {
            setTouchable(true)
            countTv?.text = "หยุดแล้ว • ทำไป $count ครั้ง"
        }
        updatePanel()
    }

    private fun step() {
        if (!running || items.isEmpty()) return
        val item = items[idx % items.size]
        idx++
        val t0 = SystemClock.uptimeMillis()
        val intervalMs = (Prefs.interval(this) * 1000).toLong().coerceAtLeast(10L)
        val built = try {
            build(item, intervalMs)
        } catch (e: Exception) {
            null
        }
        if (built == null) {
            finishStep(t0, intervalMs)
            return
        }
        if (built.third != null) animateFollower(built.third!!, built.second)
        val ok = dispatchGesture(built.first, object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) {
                finishStep(t0, intervalMs)
            }

            override fun onCancelled(gestureDescription: GestureDescription?) {
                finishStep(t0, intervalMs)
            }
        }, null)
        if (!ok) finishStep(t0, intervalMs)
    }

    private fun finishStep(t0: Long, intervalMs: Long) {
        if (!running) return
        count++
        if (count % 5 == 0 || intervalMs >= 200) countTv?.text = "ทำแล้ว $count ครั้ง"
        val limit = Prefs.repeat(this)
        if (limit > 0 && count >= limit * items.size) {
            stopRun()
            return
        }
        val wait = (intervalMs - (SystemClock.uptimeMillis() - t0)).coerceAtLeast(0L)
        handler.postDelayed({ step() }, wait)
    }

    /** สร้างท่าทาง คืนค่า (ท่าทาง, ระยะเวลา ms, เส้นทางให้ปุ่มใสวิ่งตาม) */
    private fun build(item: Item, intervalMs: Long): Triple<GestureDescription, Long, Path?>? {
        val maxD = GestureDescription.getMaxGestureDuration()
        val path = Path()
        var dur: Long
        var follow = false
        when (item) {
            is TapItem -> {
                path.moveTo(item.x.coerceAtLeast(0f), item.y.coerceAtLeast(0f))
                dur = if (item.hold) (Prefs.hold(this) * 1000).toLong()
                else (intervalMs / 2).coerceIn(5L, 40L)
            }
            is DragItem -> {
                path.moveTo(item.x1.coerceAtLeast(0f), item.y1.coerceAtLeast(0f))
                path.lineTo(item.x2.coerceAtLeast(0f), item.y2.coerceAtLeast(0f))
                dur = (Prefs.drag(this) * 1000).toLong()
                follow = true
            }
            is PathItem -> {
                var len = 0f
                item.pts.forEachIndexed { i, p ->
                    val x = p.x.coerceAtLeast(0f)
                    val y = p.y.coerceAtLeast(0f)
                    if (i == 0) path.moveTo(x, y) else {
                        path.lineTo(x, y)
                        val q = item.pts[i - 1]
                        len += hypot(p.x - q.x, p.y - q.y)
                    }
                }
                val sec = Prefs.path(this)
                dur = if (sec > 0) (sec * 1000).toLong() else (len * 0.8f).toLong().coerceAtLeast(300L)
                follow = true
            }
            else -> return null
        }
        dur = dur.coerceIn(1L, maxD)
        val stroke = GestureDescription.StrokeDescription(path, 0L, dur)
        val g = GestureDescription.Builder().addStroke(stroke).build()
        return Triple(g, dur, if (follow) path else null)
    }

    /** ปุ่มใสวิ่งไปตามเส้นตอนลาก ให้เห็นว่าลากไกลแค่ไหน */
    private fun animateFollower(path: Path, durMs: Long) {
        val pm = PathMeasure(path, false)
        val len = pm.length
        val pos = FloatArray(2)
        followAnim?.cancel()
        val a = ValueAnimator.ofFloat(0f, 1f)
        a.duration = durMs.coerceAtLeast(1L)
        a.interpolator = LinearInterpolator()
        a.addUpdateListener { v ->
            pm.getPosTan(len * (v.animatedValue as Float), pos, null)
            canvas?.follower = PointF(pos[0], pos[1])
            canvas?.invalidate()
        }
        a.start()
        followAnim = a
    }
}
