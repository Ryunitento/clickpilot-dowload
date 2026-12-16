package app.clickpilot

import android.content.Context

/** ค่าตั้งค่าที่แชร์ระหว่างหน้าแอปกับแผงลอย */
object Prefs {
    private fun sp(c: Context) = c.getSharedPreferences("clickpilot", Context.MODE_PRIVATE)

    private fun getD(c: Context, key: String, def: Double): Double =
        sp(c).getString(key, null)?.toDoubleOrNull() ?: def

    private fun putD(c: Context, key: String, v: Double) {
        sp(c).edit().putString(key, v.toString()).apply()
    }

    fun interval(c: Context) = getD(c, "interval", 0.1).coerceAtLeast(0.01)
    fun setInterval(c: Context, v: Double) = putD(c, "interval", v.coerceAtLeast(0.01))

    fun repeat(c: Context) = getD(c, "repeat", 0.0).toInt().coerceAtLeast(0)
    fun setRepeat(c: Context, v: Double) = putD(c, "repeat", v.coerceAtLeast(0.0))

    fun hold(c: Context) = getD(c, "hold", 0.5).coerceAtLeast(0.01)
    fun setHold(c: Context, v: Double) = putD(c, "hold", v.coerceAtLeast(0.01))

    fun drag(c: Context) = getD(c, "drag", 0.3).coerceAtLeast(0.01)
    fun setDrag(c: Context, v: Double) = putD(c, "drag", v.coerceAtLeast(0.01))

    /** 0 = อัตโนมัติตามความยาวเส้น */
    fun path(c: Context) = getD(c, "path", 0.0).coerceAtLeast(0.0)
    fun setPath(c: Context, v: Double) = putD(c, "path", v.coerceAtLeast(0.0))
}
