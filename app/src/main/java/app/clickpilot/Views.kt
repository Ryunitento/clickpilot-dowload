package app.clickpilot

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PointF
import android.graphics.RectF
import android.graphics.Typeface
import android.view.MotionEvent
import android.view.View
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.sin

object Col {
    val GLASS = Color.argb(150, 125, 211, 252)
    val GLASS_LIGHT = Color.argb(175, 224, 242, 254)
    val RING = Color.parseColor("#0284c7")
    val LIGHT = Color.parseColor("#e0f2fe")
    val NAVY = Color.parseColor("#0c4a6e")
}

/** ปุ่มวงกลมสีฟ้าใส มีเลขกลางปุ่ม */
class Handle(ctx: Context) : View(ctx) {
    var label = "1"
        set(v) { field = v; invalidate() }
    var kind = "tap" // tap | hold | end

    private val d = resources.displayMetrics.density
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
    private val stroke = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val txt = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        textAlign = Paint.Align.CENTER
        typeface = Typeface.DEFAULT_BOLD
    }

    override fun onDraw(c: Canvas) {
        val r = width / 2f
        fill.color = if (kind == "end") Col.GLASS_LIGHT else Col.GLASS
        c.drawCircle(r, r, r - 3 * d, fill)
        stroke.color = Col.RING
        stroke.strokeWidth = 3.5f * d
        c.drawCircle(r, r, r - 3 * d, stroke)
        stroke.color = Col.LIGHT
        stroke.strokeWidth = 1.5f * d
        c.drawCircle(r, r, r - 9 * d, stroke)
        if (kind == "hold") {
            stroke.color = Col.NAVY
            stroke.strokeWidth = 2.5f * d
            c.drawCircle(r, r, r * 0.62f, stroke)
        }
        fill.color = Col.NAVY
        c.drawCircle(r, r, r * 0.4f, fill)
        txt.textSize = r * 0.5f
        c.drawText(label, r, r - (txt.ascent() + txt.descent()) / 2f, txt)
    }
}

/** ชั้นวาดเส้น (ลากตรง/เส้นโค้ง) และปุ่มใสที่วิ่งตามตอนกำลังลาก */
class OverlayCanvas(ctx: Context, private val provider: () -> List<Item>) : View(ctx) {
    var follower: PointF? = null

    private val d = resources.displayMetrics.density
    private val outer = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
        color = Col.RING
        strokeWidth = 10 * d
    }
    private val inner = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
        color = Color.argb(200, 125, 211, 252)
        strokeWidth = 5 * d
    }
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
    private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val txt = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        textAlign = Paint.Align.CENTER
        typeface = Typeface.DEFAULT_BOLD
        textSize = 12 * d
    }

    private fun tag(c: Canvas, x: Float, y: Float, s: String) {
        val w = txt.measureText(s) + 16 * d
        fill.color = Col.NAVY
        c.drawRoundRect(RectF(x - w / 2, y - 12 * d, x + w / 2, y + 12 * d), 12 * d, 12 * d, fill)
        c.drawText(s, x, y + 4.5f * d, txt)
    }

    override fun onDraw(c: Canvas) {
        provider().forEachIndexed { i, item ->
            when (item) {
                is DragItem -> {
                    c.drawLine(item.x1, item.y1, item.x2, item.y2, outer)
                    c.drawLine(item.x1, item.y1, item.x2, item.y2, inner)
                    val ang = atan2(item.y2 - item.y1, item.x2 - item.x1)
                    val ax = item.x1 + (item.x2 - item.x1) * 0.7f
                    val ay = item.y1 + (item.y2 - item.y1) * 0.7f
                    val s = 11 * d
                    val tri = Path()
                    tri.moveTo(ax + cos(ang) * s, ay + sin(ang) * s)
                    tri.lineTo(ax + cos(ang + 2.4f) * s, ay + sin(ang + 2.4f) * s)
                    tri.lineTo(ax + cos(ang - 2.4f) * s, ay + sin(ang - 2.4f) * s)
                    tri.close()
                    fill.color = Col.NAVY
                    c.drawPath(tri, fill)
                    val len = hypot(item.x2 - item.x1, item.y2 - item.y1)
                    tag(c, (item.x1 + item.x2) / 2, (item.y1 + item.y2) / 2 - 26 * d, "${len.toInt()} px")
                }
                is PathItem -> {
                    val p = Path()
                    var len = 0f
                    item.pts.forEachIndexed { k, pt ->
                        if (k == 0) p.moveTo(pt.x, pt.y) else {
                            p.lineTo(pt.x, pt.y)
                            val prev = item.pts[k - 1]
                            len += hypot(pt.x - prev.x, pt.y - prev.y)
                        }
                    }
                    c.drawPath(p, outer)
                    c.drawPath(p, inner)
                    val e = item.pts.last()
                    fill.color = Col.GLASS_LIGHT
                    c.drawCircle(e.x, e.y, 11 * d, fill)
                    ring.color = Col.RING
                    ring.strokeWidth = 3 * d
                    c.drawCircle(e.x, e.y, 11 * d, ring)
                    val s0 = item.pts.first()
                    fill.color = Col.NAVY
                    c.drawCircle(s0.x, s0.y, 15 * d, fill)
                    ring.color = Col.LIGHT
                    c.drawCircle(s0.x, s0.y, 15 * d, ring)
                    c.drawText((i + 1).toString(), s0.x, s0.y + 4.5f * d, txt)
                    tag(c, s0.x, s0.y - 32 * d, "${len.toInt()} px")
                }
                else -> {}
            }
        }
        follower?.let {
            fill.color = Col.GLASS
            c.drawCircle(it.x, it.y, 24 * d, fill)
            ring.color = Col.RING
            ring.strokeWidth = 3 * d
            c.drawCircle(it.x, it.y, 24 * d, ring)
            ring.color = Col.LIGHT
            ring.strokeWidth = 1.5f * d
            c.drawCircle(it.x, it.y, 17 * d, ring)
        }
    }
}

/** หน้าจอวาดเส้นด้วยนิ้ว (โค้งได้ ยาวเท่าไหร่ก็ได้) */
class DrawView(ctx: Context, private val onDone: (List<PointF>?) -> Unit) : View(ctx) {
    private val d = resources.displayMetrics.density
    private val pts = ArrayList<PointF>()
    private val cancelRect = RectF()
    private var finished = false

    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
        color = Color.parseColor("#7dd3fc")
        strokeWidth = 7 * d
    }
    private val txt = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        textAlign = Paint.Align.CENTER
        typeface = Typeface.DEFAULT_BOLD
        textSize = 15 * d
    }
    private val box = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Col.NAVY }

    override fun onSizeChanged(w: Int, h: Int, ow: Int, oh: Int) {
        cancelRect.set(w - 120 * d, 28 * d, w - 16 * d, 76 * d)
    }

    override fun onDraw(c: Canvas) {
        c.drawColor(Color.argb(130, 0, 0, 0))
        c.drawText("วาดเส้นด้วยนิ้ว (โค้งได้) แล้วปล่อยเพื่อบันทึก", width / 2f, 120 * d, txt)
        c.drawRoundRect(cancelRect, 14 * d, 14 * d, box)
        c.drawText("ยกเลิก", cancelRect.centerX(), cancelRect.centerY() + 5 * d, txt)
        if (pts.size >= 2) {
            val p = Path()
            pts.forEachIndexed { i, pt -> if (i == 0) p.moveTo(pt.x, pt.y) else p.lineTo(pt.x, pt.y) }
            c.drawPath(p, line)
        }
    }

    private fun finish(result: List<PointF>?) {
        if (finished) return
        finished = true
        onDone(result)
    }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                if (cancelRect.contains(e.x, e.y)) {
                    finish(null)
                } else {
                    pts.clear()
                    pts.add(PointF(e.rawX, e.rawY))
                }
            }
            MotionEvent.ACTION_MOVE -> {
                if (pts.isNotEmpty()) {
                    val last = pts.last()
                    if (hypot(e.rawX - last.x, e.rawY - last.y) >= 4 * d) {
                        pts.add(PointF(e.rawX, e.rawY))
                        invalidate()
                    }
                }
            }
            MotionEvent.ACTION_UP -> {
                if (pts.size >= 2) {
                    var out: List<PointF> = ArrayList(pts)
                    if (out.size > 2000) {
                        val step = (out.size + 1999) / 2000
                        out = out.filterIndexed { i, _ -> i % step == 0 } + out.last()
                    }
                    finish(out)
                } else {
                    finish(null)
                }
            }
        }
        return true
    }
}
