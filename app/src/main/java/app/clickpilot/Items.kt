package app.clickpilot

import android.graphics.PointF
import android.view.WindowManager

/** สิ่งที่โปรแกรมจะทำทีละอัน วนตามลำดับ */
abstract class Item

class TapItem(var x: Float, var y: Float, val hold: Boolean) : Item() {
    var handle: Handle? = null
    var lp: WindowManager.LayoutParams? = null
}

class DragItem(var x1: Float, var y1: Float, var x2: Float, var y2: Float) : Item() {
    var hA: Handle? = null
    var lpA: WindowManager.LayoutParams? = null
    var hB: Handle? = null
    var lpB: WindowManager.LayoutParams? = null
}

class PathItem(val pts: List<PointF>) : Item()
