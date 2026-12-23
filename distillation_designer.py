import csv
import math
from dataclasses import dataclass
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.ticker import AutoMinorLocator
from matplotlib import font_manager, rcParams


@dataclass
class Comp:
    no: int
    name: str
    F: float
    A: float
    B: float
    C: float


BASE_COMPS = [
    Comp(1, "C2H6",   0.6,   20.5565, 1511.42, -17.16),
    Comp(2, "C3H8",   204.6, 20.6188, 1872.46, -25.16),
    Comp(3, "iC4H10", 18.0,  20.4309, 2032.73, -33.15),
    Comp(4, "nC4H10", 92.0,  20.5710, 2154.90, -34.42),
    Comp(5, "iC5H12", 0.4,   20.5266, 2348.67, -40.05),
]


def psat_kpa(c: Comp, T: float) -> float:
    """Antoine equation: p[Pa] = exp(A - B/(C + T)); return kPa."""
    if T <= 0 or c.C + T <= 0:
        raise ValueError(f"不正な温度です: T={T} K")
    return math.exp(c.A - c.B / (c.C + T)) / 1000.0


# This design defines propane (No.2) and n-butane (No.4) as the light/heavy keys.
LIGHT_KEY_NO = 2
HEAVY_KEY_NO = 4

# Absolute zero is -273.15 degC; all degC/K conversions use this offset.
KELVIN_OFFSET = 273.15


def celsius_to_kelvin(t_celsius: float) -> float:
    return t_celsius + KELVIN_OFFSET


def kelvin_to_celsius(t_kelvin: float) -> float:
    return t_kelvin - KELVIN_OFFSET

# The default split reproduces the final distillate flow rates printed in the PDF:
# [0.6, 204.0, 1.0, 0.3, 0.0] kmol/h for the base feed.
DEFAULT_DISTILLATE_RECOVERY = (
    1.0,
    204.0 / 204.6,
    1.0 / 18.0,
    0.3 / 92.0,
    0.0,
)


def bubble_point_temperature(comps, liquid_x, pressure_kpa,
                             t_low=250.0, t_high=450.0):
    """Solve sum(x_i * Psat_i(T)) = P by bisection."""
    if pressure_kpa <= 0:
        raise ValueError("気液平衡計算の圧力は正である必要があります。")
    if len(comps) != len(liquid_x):
        raise ValueError("成分数と液組成の要素数が一致しません。")
    if any((not math.isfinite(x)) or x < 0 for x in liquid_x):
        raise ValueError("液組成に負値または非有限値があります。")
    x_sum = sum(liquid_x)
    if not math.isclose(x_sum, 1.0, rel_tol=0.0, abs_tol=1e-8):
        raise ValueError(f"液組成の合計が1ではありません: sum(x)={x_sum:.12g}")

    def residual(T):
        return sum(x * psat_kpa(c, T) for c, x in zip(comps, liquid_x)) - pressure_kpa

    f_low, f_high = residual(t_low), residual(t_high)
    if not (math.isfinite(f_low) and math.isfinite(f_high)) or f_low > 0 or f_high < 0:
        raise RuntimeError(
            "沸点を探索区間内で括れませんでした。"
            f" P={pressure_kpa:.6g} kPa, "
            f"f({t_low:g} K)={f_low:.6g}, f({t_high:g} K)={f_high:.6g}"
        )

    for _ in range(160):
        t_mid = 0.5 * (t_low + t_high)
        f_mid = residual(t_mid)
        if abs(f_mid) <= 1e-10 * max(1.0, pressure_kpa):
            return t_mid
        if f_mid < 0:
            t_low = t_mid
        else:
            t_high = t_mid
    return 0.5 * (t_low + t_high)


def dew_point_temperature(comps, vapor_y, pressure_kpa,
                          t_low=250.0, t_high=450.0):
    """Solve sum(P * y_i / Psat_i(T)) = 1 by bisection (dew point).

    This is the lecture handout's equation for the top-stage temperature T1,
    where the vapour leaving stage 1 has the distillate composition y1i = xDi.
    """
    if pressure_kpa <= 0:
        raise ValueError("気液平衡計算の圧力は正である必要があります。")
    if len(comps) != len(vapor_y):
        raise ValueError("成分数と気相組成の要素数が一致しません。")
    if any((not math.isfinite(y)) or y < 0 for y in vapor_y):
        raise ValueError("気相組成に負値または非有限値があります。")
    y_sum = sum(vapor_y)
    if not math.isclose(y_sum, 1.0, rel_tol=0.0, abs_tol=1e-8):
        raise ValueError(f"気相組成の合計が1ではありません: sum(y)={y_sum:.12g}")

    def residual(T):
        return sum(pressure_kpa * y / psat_kpa(c, T)
                   for c, y in zip(comps, vapor_y)) - 1.0

    f_low, f_high = residual(t_low), residual(t_high)
    if not (math.isfinite(f_low) and math.isfinite(f_high)) or f_low < 0 or f_high > 0:
        raise RuntimeError(
            "露点を探索区間内で括れませんでした。"
            f" P={pressure_kpa:.6g} kPa, "
            f"f({t_low:g} K)={f_low:.6g}, f({t_high:g} K)={f_high:.6g}"
        )

    for _ in range(160):
        t_mid = 0.5 * (t_low + t_high)
        f_mid = residual(t_mid)
        if abs(f_mid) <= 1e-10:
            return t_mid
        if f_mid > 0:
            t_low = t_mid
        else:
            t_high = t_mid
    return 0.5 * (t_low + t_high)


def top_stage_temperature(comps, xD, P1, t1_mode="dew"):
    """T1 by the selected method: 'dew' (handout) or 'bubble'."""
    if t1_mode == "dew":
        return dew_point_temperature(comps, xD, P1)
    if t1_mode == "bubble":
        return bubble_point_temperature(comps, xD, P1)
    raise ValueError(f"塔頂温度の解法が不正です: {t1_mode!r}（'dew' か 'bubble'）")


def molokanov_Y(X: float) -> float:
    if not math.isfinite(X) or X <= 0:
        raise ValueError(f"Molokanov式のXは正である必要があります: X={X}")
    exponent = (
        ((1.0 + 54.4 * X) / (11.0 + 117.2 * X))
        * ((X - 1.0) / math.sqrt(X))
    )
    return 1.0 - math.exp(exponent)


def fenske_all_pairs(comps, top_flow, bottom_flow, T_top, T_bottom):
    """
    Fenske equation for every component pair.
    For i (more volatile) and j (less volatile):
      Sm = ln[(D_i / D_j) * (B_j / B_i)] / ln(alpha_av)
    Pairs with an exactly zero product flow are reported as NaN; use a trace
    component amount only when intentionally performing the limiting check
    described in the PDF.
    """
    pairs = []
    n = len(comps)
    for i in range(n):
        for j in range(i + 1, n):
            di, bi = top_flow[i], bottom_flow[i]
            dj, bj = top_flow[j], bottom_flow[j]
            if min(di, bi, dj, bj) <= 1e-12:
                pairs.append((f"{comps[i].no}-{comps[j].no}", float("nan")))
                continue

            alpha_top = psat_kpa(comps[i], T_top) / psat_kpa(comps[j], T_top)
            alpha_bottom = psat_kpa(comps[i], T_bottom) / psat_kpa(comps[j], T_bottom)
            alpha_av = math.sqrt(alpha_top * alpha_bottom)
            if alpha_av <= 1.0:
                raise ValueError(
                    f"Fenske pair {comps[i].no}-{comps[j].no}: "
                    "成分の揮発度順がNo.順と一致していません。"
                )

            # Use logarithms separately to avoid overflow for large flow ratios.
            log_separation = math.log(di) - math.log(dj) + math.log(bj) - math.log(bi)
            Sm = log_separation / math.log(alpha_av)
            pairs.append((f"{comps[i].no}-{comps[j].no}", Sm))
    return pairs


def adjust_split_fenske(comps, d_flow, b_flow, TR, dP_pipe, dP_tray,
                        t1_mode="dew", max_iter=100, tol=1e-10):
    """Redistribute non-key components so every Fenske pair gives the same Sm.

    The key-component split (light/heavy key distillate flows) is kept as
    given; each non-key component i is redistributed with
        d_i / b_i = (d_HK / b_HK) * alpha_i,HK,av ** Sm
    where Sm is the key-pair minimum step count and alpha_i,HK,av is the
    geometric-mean relative volatility against the heavy key.  Pressures and
    top/bottom temperatures are recomputed each iteration because they depend
    on the compositions.  Returns (d_flow, b_flow, history); every iteration
    is recorded in history so the adjustment can be traced afterwards.
    """
    index = {c.no: i for i, c in enumerate(comps)}
    lk, hk = index[LIGHT_KEY_NO], index[HEAVY_KEY_NO]
    d = [float(v) for v in d_flow]
    b = [float(v) for v in b_flow]
    history = []
    for iteration in range(1, max_iter + 1):
        D, B = sum(d), sum(b)
        xD = [v / D for v in d]
        xB = [v / B for v in b]
        PR = sum(x * psat_kpa(c, TR) for c, x in zip(comps, xD))
        P1 = PR + dP_pipe
        PW = P1 + dP_tray
        T1 = top_stage_temperature(comps, xD, P1, t1_mode)
        TW = bubble_point_temperature(comps, xB, PW)
        pair_dict = dict(fenske_all_pairs(comps, d, b, T1, TW))
        Sm = pair_dict.get(f"{LIGHT_KEY_NO}-{HEAVY_KEY_NO}", float("nan"))
        if not math.isfinite(Sm) or Sm <= 0:
            raise RuntimeError("分配自動調整：キー成分のSmを計算できません。")
        if b[hk] <= 0 or d[hk] <= 0:
            raise RuntimeError("分配自動調整：高沸点限界成分の留出・缶出流量が正である必要があります。")
        log_r_hk = math.log(d[hk]) - math.log(b[hk])
        new_d = list(d)
        for i, c in enumerate(comps):
            if i in (lk, hk):
                continue
            alpha_av = math.sqrt(
                (psat_kpa(c, T1) / psat_kpa(comps[hk], T1))
                * (psat_kpa(c, TW) / psat_kpa(comps[hk], TW))
            )
            log_r = log_r_hk + Sm * math.log(alpha_av)
            # d_i = F_i * r/(1+r), evaluated stably for very large/small r.
            if log_r >= 0:
                new_d[i] = c.F / (1.0 + math.exp(-log_r))
            else:
                r = math.exp(log_r)
                new_d[i] = c.F * r / (1.0 + r)
        change = max(abs(new_d[i] - d[i]) for i in range(len(comps)))
        history.append({
            "iteration": iteration, "D": D, "B": B,
            "PR": PR, "P1": P1, "PW": PW, "T1": T1, "TW": TW,
            "Sm": Sm, "d_flow": list(new_d),
            "b_flow": [c.F - v for c, v in zip(comps, new_d)],
            "max_change": change,
        })
        d = new_d
        b = [c.F - v for c, v in zip(comps, d)]
        if change <= tol:
            break
    if not history or history[-1]["max_change"] > tol:
        final_change = history[-1]["max_change"] if history else float("inf")
        raise RuntimeError(
            "分配自動調整が収束しませんでした。"
            f" max_iter={max_iter}, 最終最大変化量={final_change:.6g}, tol={tol:.6g}"
        )
    return d, b, history


def solve_q_flash(comps, zF, PF, TF):
    """
    Solve the non-trivial flash equation for q (liquid fraction):
      sum[z_i / (q + (1-q) K_i)] = 1,  0 <= q < 1.
    q=1 is an algebraic trivial root and is deliberately excluded.
    """
    if PF <= 0:
        raise ValueError("フラッシュ圧力 PF は正である必要があります。")
    if len(comps) != len(zF):
        raise ValueError("成分数と原料組成の要素数が一致しません。")

    K = [psat_kpa(c, TF) / PF for c in comps]
    if any((not math.isfinite(k)) or k <= 0 for k in K):
        raise RuntimeError("フラッシュ平衡定数Kに不正な値があります。")

    def f(q):
        denom = [q + (1.0 - q) * k for k in K]
        if any(d <= 0 for d in denom):
            return float("nan")
        return sum(z / d for z, d in zip(zF, denom)) - 1.0

    f0 = f(0.0)
    q_hi = 1.0 - 1e-10
    f_hi = f(q_hi)
    if not (math.isfinite(f0) and math.isfinite(f_hi)):
        raise RuntimeError("フラッシュ関数の評価に失敗しました。")

    # With no interior root, select the physically meaningful endpoint.
    if f0 <= 0.0:
        return 0.0, K, f
    if f_hi >= 0.0:
        return 1.0, K, f

    lo, hi = 0.0, q_hi
    for _ in range(180):
        mid = 0.5 * (lo + hi)
        f_mid = f(mid)
        if abs(f_mid) <= 1e-13:
            return mid, K, f
        if f_mid > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi), K, f


def underwood_solve(comps, zF, xD, q, TF,
                    light_key_no=LIGHT_KEY_NO,
                    heavy_key_no=HEAVY_KEY_NO):
    """
    Underwood roots are searched only between the light-key and heavy-key
    relative volatilities. The roots outside this interval are not valid
    roots for the selected key-component split.
    """
    pF = [psat_kpa(c, TF) for c in comps]
    alphas = [pF[0] / p for p in pF]
    no_to_index = {c.no: i for i, c in enumerate(comps)}
    if light_key_no not in no_to_index or heavy_key_no not in no_to_index:
        raise ValueError("指定されたキー成分が成分表にありません。")

    lk_index = no_to_index[light_key_no]
    hk_index = no_to_index[heavy_key_no]
    alpha_lk = alphas[lk_index]
    alpha_hk = alphas[hk_index]
    if not alpha_lk < alpha_hk:
        raise ValueError(
            "軽沸点キーと重沸点キーの相対揮発度の順序が不正です。"
        )
    if zF[lk_index] <= 0 or zF[hk_index] <= 0:
        raise ValueError("軽沸点キーと重沸点キーは原料中に存在する必要があります。")

    def g(k):
        return k * sum(z / (k - a) for z, a in zip(zF, alphas)) - (1.0 - q)

    # A zero-feed component contributes no pole to g(k), so omit it from
    # the interval partition instead of trying to bracket a nonexistent root.
    poles = sorted({
        float(a) for z, a in zip(zF, alphas)
        if z > 0 and alpha_lk <= a <= alpha_hk
    })
    if len(poles) < 2:
        raise RuntimeError("キー成分間にUnderwoodの極が見つかりません。")

    roots = []
    for pole_a, pole_b in zip(poles[:-1], poles[1:]):
        gap = pole_b - pole_a
        eps = min(gap * 1e-8, max(1e-12, 1e-10 * max(1.0, abs(pole_a), abs(pole_b))))
        lo, hi = pole_a + eps, pole_b - eps
        g_lo, g_hi = g(lo), g(hi)
        if not (math.isfinite(g_lo) and math.isfinite(g_hi)) or g_lo * g_hi > 0:
            raise RuntimeError(
                f"Underwood根を括れません: k=({pole_a:.8g}, {pole_b:.8g}), "
                f"g(lo)={g_lo:.6g}, g(hi)={g_hi:.6g}"
            )

        for _ in range(180):
            mid = 0.5 * (lo + hi)
            g_mid = g(mid)
            if abs(g_mid) <= 1e-12:
                lo = hi = mid
                break
            if g_lo * g_mid > 0:
                lo, g_lo = mid, g_mid
            else:
                hi = mid
        roots.append(0.5 * (lo + hi))

    rms = []
    for k in roots:
        rm = k * sum(x / (k - a) for x, a in zip(xD, alphas)) - 1.0
        if not math.isfinite(rm) or rm <= 0:
            raise RuntimeError(
                f"キー範囲内のUnderwood根 k={k:.8g} から"
                f"正の最小還流比を得られません: Rm={rm}"
            )
        rms.append(rm)

    if not rms:
        raise RuntimeError("有効なUnderwood根がありません。")
    return alphas, g, roots, rms, sum(rms) / len(rms)


# Temperature intervals printed in the supplied process-design handout [K].
# The supplied Antoine coefficients are still evaluated outside these intervals,
# as the handout itself does, but the UI explicitly warns about extrapolation.
ANTOINE_T_RANGES = {
    1: (130.0, 199.0),
    2: (164.0, 249.0),
    3: (187.0, 280.0),
    4: (195.0, 290.0),
    5: (216.0, 322.0),
}


def kirkbride_feed_location(comps, feed_flow, distillate_flow, bottoms_flow,
                            F_total, D_total, B_total, N_total,
                            light_key_no=LIGHT_KEY_NO,
                            heavy_key_no=HEAVY_KEY_NO):
    """Estimate feed location using the empirical Kirkbride correlation.

    N_R/N_S = [(B/D)(z_HK/z_LK)(x_B,LK/x_D,HK)^2]^0.206
    N_R and N_S are theoretical stages above and below the feed.
    """
    index = {c.no: i for i, c in enumerate(comps)}
    if light_key_no not in index or heavy_key_no not in index:
        raise ValueError("Kirkbride計算用のキー成分が成分表にありません。")
    lk, hk = index[light_key_no], index[heavy_key_no]

    z_lk = feed_flow[lk] / F_total
    z_hk = feed_flow[hk] / F_total
    x_b_lk = bottoms_flow[lk] / B_total
    x_d_hk = distillate_flow[hk] / D_total
    values = (z_lk, z_hk, x_b_lk, x_d_hk, D_total, B_total, N_total)
    if any((not math.isfinite(v)) or v <= 0 for v in values):
        raise ValueError(
            "Kirkbride式に必要なキー成分濃度・製品流量が0以下です。"
            "キー成分の分離流量を確認してください。"
        )

    bracket = (B_total / D_total) * (z_hk / z_lk) * (x_b_lk / x_d_hk) ** 2
    if bracket <= 0 or not math.isfinite(bracket):
        raise ValueError("Kirkbride式の括弧内が正の有限値になりません。")
    ratio = bracket ** 0.206
    n_rectifying = N_total * ratio / (1.0 + ratio)
    n_stripping = N_total / (1.0 + ratio)
    return {
        "ratio": ratio,
        "bracket": bracket,
        "z_lk": z_lk,
        "z_hk": z_hk,
        "x_b_lk": x_b_lk,
        "x_d_hk": x_d_hk,
        "N_rectifying": n_rectifying,
        "N_stripping": n_stripping,
        "feed_stage_from_top": max(1, math.ceil(n_rectifying)),
    }


def mccabe_thiele_data(comps, feed_flow, distillate_flow, bottoms_flow,
                       xD_all, xB_all, q, reflux_ratio, T_top, T_bottom,
                       light_key_no=LIGHT_KEY_NO,
                       heavy_key_no=HEAVY_KEY_NO,
                       max_stages=300):
    """Build a pseudo-binary McCabe-Thiele diagram for the selected key pair.

    This is an explanatory approximation for the multicomponent column: the
    x/y coordinates are normalized only over the light-key/heavy-key pair and
    the equilibrium curve uses a constant geometric-mean relative volatility.
    It is not a rigorous multicomponent stage-by-stage simulation.
    """
    index = {c.no: i for i, c in enumerate(comps)}
    lk, hk = index[light_key_no], index[heavy_key_no]
    key_feed_total = feed_flow[lk] + feed_flow[hk]
    key_dist_total = distillate_flow[lk] + distillate_flow[hk]
    key_bottom_total = bottoms_flow[lk] + bottoms_flow[hk]
    if min(key_feed_total, key_dist_total, key_bottom_total) <= 0:
        raise ValueError("McCabe-Thiele作図に必要なキー成分流量が不足しています。")

    x_d = distillate_flow[lk] / key_dist_total
    x_b = bottoms_flow[lk] / key_bottom_total
    z_f = feed_flow[lk] / key_feed_total

    alpha_top = psat_kpa(comps[lk], T_top) / psat_kpa(comps[hk], T_top)
    alpha_bottom = psat_kpa(comps[lk], T_bottom) / psat_kpa(comps[hk], T_bottom)
    alpha_av = math.sqrt(alpha_top * alpha_bottom)
    if not (alpha_av > 1.0 and 0.0 <= x_b < x_d <= 1.0):
        raise ValueError("McCabe-Thieleのキー成分組成または相対揮発度が不正です。")

    m_rect = reflux_ratio / (reflux_ratio + 1.0)
    b_rect = x_d / (reflux_ratio + 1.0)

    if abs(q - 1.0) < 1e-8:
        x_q = z_f
        y_q = m_rect * x_q + b_rect
        qline = {"vertical": True, "x": x_q, "m": None, "b": None}
    else:
        m_q = q / (q - 1.0)
        b_q = -z_f / (q - 1.0)
        denominator = m_rect - m_q
        if abs(denominator) < 1e-12:
            raise RuntimeError("q線と精留部操作線の交点を求められません。")
        x_q = (b_q - b_rect) / denominator
        y_q = m_rect * x_q + b_rect
        qline = {"vertical": False, "x": None, "m": m_q, "b": b_q}

    if not (x_b < x_q < x_d and 0.0 < y_q < 1.0):
        raise RuntimeError(
            "McCabe-Thieleのq線と精留部操作線の交点がキー成分組成範囲外です。"
            f" xq={x_q:.6g}, yq={y_q:.6g}; 二成分近似の適用性を確認してください。"
        )

    # Stripping line passes through the feed intersection and the bottoms point
    # (x_B, x_B), consistent with the usual total-reboiler construction.
    m_strip = (y_q - x_b) / (x_q - x_b)
    b_strip = x_b - m_strip * x_b

    def y_equilibrium(x):
        return alpha_av * x / (1.0 + (alpha_av - 1.0) * x)

    def x_equilibrium(y):
        denominator = alpha_av - (alpha_av - 1.0) * y
        if denominator <= 0:
            raise RuntimeError("平衡曲線の逆関数の分母が0以下になりました。")
        return y / denominator

    # McCabe staircase: total condenser is not counted; the reboiler-side
    # equilibrium contact is included by the final staircase step convention.
    step_x = [x_d]
    step_y = [x_d]
    current_y = x_d
    stages = 0
    for _ in range(max_stages):
        x_eq = x_equilibrium(current_y)
        step_x.append(x_eq)
        step_y.append(current_y)
        stages += 1
        if x_eq <= x_b:
            break
        if x_eq >= x_q:
            next_y = m_rect * x_eq + b_rect
        else:
            next_y = m_strip * x_eq + b_strip
        if not math.isfinite(next_y) or next_y <= 0:
            raise RuntimeError("McCabe-Thiele階段作図が下端に到達する前に停止しました。")
        step_x.append(x_eq)
        step_y.append(next_y)
        if next_y >= current_y - 1e-12:
            raise RuntimeError("McCabe-Thiele階段作図が収束しません。還流比とキー成分を確認してください。")
        current_y = next_y
    else:
        raise RuntimeError(f"McCabe-Thiele作図が{max_stages}段以内に完了しませんでした。")

    return {
        "xD": x_d, "xB": x_b, "zF": z_f,
        "alpha_top": alpha_top, "alpha_bottom": alpha_bottom,
        "alpha_av": alpha_av,
        "m_rect": m_rect, "b_rect": b_rect,
        "m_strip": m_strip, "b_strip": b_strip,
        "xq": x_q, "yq": y_q, "qline": qline,
        "step_x": step_x, "step_y": step_y,
        "stages": stages,
        "stage_convention": "全縮器は段数に含めず、再沸器側の平衡接触を含む階段作図",
    }


def configure_japanese_font():
    """Prefer an installed Japanese font; keep the script portable on Windows."""
    available = {entry.name for entry in font_manager.fontManager.ttflist}
    for candidate in ("Yu Gothic", "Meiryo", "MS Gothic", "Noto Sans CJK JP", "IPAexGothic", "IPAGothic"):
        if candidate in available:
            rcParams["font.family"] = candidate
            return candidate
    # Matplotlib will use its default font if none of the candidates exists.
    return None


configure_japanese_font()


def apply_axes_style(ax, *, right_ticks=True):
    """Style axes like the supplied plot: no grid, ticks directed inward."""
    ax.grid(False)
    ax.minorticks_on()
    ax.tick_params(axis="both", which="major", direction="in",
                   length=8, width=1.4, top=True, right=right_ticks)
    ax.tick_params(axis="both", which="minor", direction="in",
                   length=4, width=1.0, top=True, right=right_ticks)
    for spine in ax.spines.values():
        spine.set_linewidth(1.4)


# All figures are monochrome (black/grey, distinguished by line style and
# marker) so they stay readable in black-and-white printing.
MONO = {
    "black": "#000000",
    "dark": "#333333",
    "mid": "#666666",
    "light": "#999999",
    "pale": "#bbbbbb",
}


def place_legend(ax, legend_outside=True, **kwargs):
    """Place the legend outside the plot area (right) or inside it."""
    if legend_outside:
        return ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1.0),
                         borderaxespad=0.0, **kwargs)
    return ax.legend(loc="best", **kwargs)


def make_mccabe_figure(res, figsize=(7.2, 6.0), legend_outside=None):
    fig = Figure(figsize=figsize, dpi=100)
    ax = fig.add_subplot(111)
    data = res.get("mccabe")
    if data is None:
        ax.text(0.5, 0.5, "McCabe–Thiele図を作成できませんでした。\n" +
                res.get("mccabe_error", "キー成分条件を確認してください。"),
                ha="center", va="center", wrap=True)
        ax.set_axis_off()
        fig.tight_layout()
        return fig
    xs = [i / 400 for i in range(401)]
    alpha = data["alpha_av"]
    ys = [alpha * x / (1.0 + (alpha - 1.0) * x) for x in xs]
    if legend_outside is None:
        legend_outside = res.get("legend_outside", True)
    ax.plot(xs, ys, label="気液平衡曲線", linewidth=2.0, color=MONO["black"])
    ax.plot([0, 1], [0, 1], linestyle="--", linewidth=1.0, label="対角線 y=x",
            color=MONO["light"])

    xr = [data["xq"] + (data["xD"] - data["xq"]) * i / 100 for i in range(101)]
    ax.plot(xr, [data["m_rect"] * x + data["b_rect"] for x in xr],
            label="精留部操作線", linewidth=1.8, color=MONO["dark"],
            linestyle="-")
    xs_strip = [data["xB"] + (data["xq"] - data["xB"]) * i / 100 for i in range(101)]
    ax.plot(xs_strip, [data["m_strip"] * x + data["b_strip"] for x in xs_strip],
            label="回収部操作線", linewidth=1.8, color=MONO["dark"],
            linestyle="--")

    if data["qline"]["vertical"]:
        ax.axvline(data["qline"]["x"], linestyle=":", linewidth=1.4, label="q線",
                   color=MONO["mid"])
    else:
        qdata = data["qline"]
        qx = [i / 200 for i in range(201)]
        qy = [qdata["m"] * x + qdata["b"] for x in qx]
        ax.plot(qx, qy, linestyle=":", linewidth=1.4, label="q線",
                color=MONO["mid"])

    ax.plot(data["step_x"], data["step_y"], linewidth=1.35,
            label=f"階段作図 ({data['stages']}段)", color=MONO["black"],
            linestyle="-.")
    ax.scatter([data["xD"], data["xB"], data["zF"]],
               [data["xD"], data["xB"], data["zF"]], s=24, zorder=5,
               facecolors="white", edgecolors=MONO["black"])
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.set_xlabel("液相キー成分モル分率 x (C3H8 / (C3H8+n-C4H10))")
    ax.set_ylabel("気相キー成分モル分率 y")
    ax.set_title(
        "McCabe–Thiele法（プロパン／n-ブタン擬二成分近似）\n"
        f"αav={data['alpha_av']:.4f}, R={res['R']:.4f}, q={res['q']:.4f}"
    )
    apply_axes_style(ax)
    # The x/y mole-fraction axes must remain geometrically equal.  This avoids
    # horizontal stretching when the Tk window is maximized or resized.
    ax.set_aspect("equal", adjustable="box")
    place_legend(ax, legend_outside, fontsize=8)
    # Reserve a stable legend/title margin instead of tight_layout(), whose
    # result can vary with the first canvas size and clip on later resizes.
    if legend_outside:
        fig.subplots_adjust(left=0.13, right=0.73, bottom=0.13, top=0.84)
    else:
        fig.subplots_adjust(left=0.13, right=0.96, bottom=0.13, top=0.84)
    return fig


def make_stream_profile_figure(res, figsize=(7.2, 5.2), legend_outside=None):
    """Dual-y-axis stream-state plot: temperature (left), pressure (right)."""
    fig = Figure(figsize=figsize, dpi=100)
    ax_t = fig.add_subplot(111)
    ax_p = ax_t.twinx()
    labels = ["留出液", "原料", "缶出液"]
    positions = [1, 2, 3]
    temperatures = [res["TR"], res["TF"], res["TW"]]
    pressures = [res["PR"], res["PF"], res["PW"]]
    if legend_outside is None:
        legend_outside = res.get("legend_outside", True)
    line_t, = ax_t.plot(positions, temperatures, marker="o", linewidth=2.0,
                        label="温度 [K]", color=MONO["black"],
                        markerfacecolor="white", linestyle="-")
    line_p, = ax_p.plot(positions, pressures, marker="x", markersize=8,
                        markeredgewidth=2.0, linewidth=2.0,
                        label="圧力 [kPa]", color=MONO["mid"],
                        linestyle="--")
    ax_t.set_xticks(positions, labels)
    ax_t.set_xlim(0.7, 3.3)
    ax_t.set_ylabel("温度 [K]")
    ax_p.set_ylabel("圧力 [kPa]")
    ax_t.set_xlabel("プロセス流れ")
    ax_t.set_title("各流れの温度・圧力（左右第二軸）")
    apply_axes_style(ax_t, right_ticks=False)
    apply_axes_style(ax_p, right_ticks=True)
    ax_t.tick_params(axis="y", right=False)
    ax_p.tick_params(axis="x", top=True, direction="in", labeltop=False)
    if legend_outside:
        ax_t.legend([line_t, line_p],
                    [line_t.get_label(), line_p.get_label()],
                    loc="upper left", bbox_to_anchor=(1.14, 1.0),
                    borderaxespad=0.0)
    else:
        ax_t.legend([line_t, line_p],
                    [line_t.get_label(), line_p.get_label()], loc="best")
    fig.tight_layout()
    return fig


def make_diagnostic_figure(res, figsize=(10.0, 4.4), legend_outside=None):
    fig = Figure(figsize=figsize, dpi=100)
    ax_q = fig.add_subplot(121)
    ax_k = fig.add_subplot(122)

    if legend_outside is None:
        legend_outside = res.get("legend_outside", True)
    qs = [i / 1000 for i in range(1001)]
    fs = [res["q_func"](q) for q in qs]
    ax_q.plot(qs, fs, linewidth=1.8, label="f(q)", color=MONO["black"])
    ax_q.axhline(0.0, linestyle="--", linewidth=1.0, color=MONO["light"])
    ax_q.axvline(res["q"], linestyle=":", linewidth=1.4,
                 label=f"q={res['q']:.5f}", color=MONO["mid"])
    ax_q.set_xlabel("q")
    ax_q.set_ylabel("f(q)")
    ax_q.set_title("フラッシュ方程式")
    apply_axes_style(ax_q)
    if legend_outside:
        ax_q.legend(fontsize=8, loc="upper center",
                    bbox_to_anchor=(0.5, -0.16), borderaxespad=0.0, ncol=2)
    else:
        ax_q.legend(fontsize=8)

    alphas = res["alphas"]
    low, high = min(alphas), max(alphas)
    pad = max(0.5, (high - low) * 0.06)
    ks = [low - pad + (high - low + 2 * pad) * i / 1600 for i in range(1601)]
    gs = []
    for k in ks:
        if any(abs(k - a) < 0.025 for a in alphas):
            gs.append(float("nan"))
        else:
            try:
                value = res["g_func"](k)
                gs.append(value if math.isfinite(value) and abs(value) < 30 else float("nan"))
            except (ZeroDivisionError, ValueError):
                gs.append(float("nan"))
    ax_k.plot(ks, gs, linewidth=1.5, label="g(k)", color=MONO["black"])
    ax_k.axhline(0.0, linestyle="--", linewidth=1.0, color=MONO["light"])
    for root in res["roots"]:
        ax_k.axvline(root, linestyle=":", linewidth=1.2, color=MONO["mid"])
    for alpha in alphas:
        ax_k.axvline(alpha, linestyle="--", linewidth=0.7, color=MONO["pale"])
    ax_k.set_xlabel("k")
    ax_k.set_ylabel("g(k)")
    ax_k.set_title("Underwood方程式")
    apply_axes_style(ax_k)
    if legend_outside:
        ax_k.legend(fontsize=8, loc="upper center",
                    bbox_to_anchor=(0.5, -0.16), borderaxespad=0.0, ncol=2)
    else:
        ax_k.legend(fontsize=8)
    fig.tight_layout()
    return fig


def save_plot_files(case_name, res, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    figures = {
        "mccabe": make_mccabe_figure(res),
        "stream_state": make_stream_profile_figure(res),
        "diagnostics": make_diagnostic_figure(res),
    }
    paths = []
    for suffix, fig in figures.items():
        path = out_dir / f"{case_name}_{suffix}.png"
        fig.savefig(path, dpi=300, bbox_inches="tight")
        paths.append(path)
    return paths

def run_case(
    case_name, comps, d_flow, b_flow,
    TF=celsius_to_kelvin(67.0), TR=celsius_to_kelvin(50.0),
    dP_pipe=73.0, dP_tray=47.0, R_mult=1.5, eta=0.8,
    plot=False, out_dir=None, *,
    t1_mode="dew", split_mode="manual", legend_outside=True,
):
    """Run one design case.

    t1_mode: 'dew' solves the handout's dew-point equation for T1,
             'bubble' solves the bubble-point equation instead.
    split_mode: 'manual' uses d_flow/b_flow as given;
                'auto' first redistributes the non-key components with
                adjust_split_fenske so all Fenske pairs agree on Sm
                (key-component split stays as given).
    Every step appends a line to res['trace'] with the formula and the
    numbers substituted into it, so the whole calculation can be followed.
    """
    out_dir = Path(out_dir) if out_dir is not None else Path(__file__).resolve().parent

    if not (len(comps) == len(d_flow) == len(b_flow)):
        raise ValueError("成分表・留出流量・缶出流量の要素数が一致しません。")
    if not math.isfinite(TF) or not math.isfinite(TR) or TF <= 0 or TR <= 0:
        raise ValueError("原料温度TFとレシーバー温度TRは正の有限値で入力してください。")
    if (not math.isfinite(dP_pipe) or not math.isfinite(dP_tray)
            or dP_pipe < 0 or dP_tray < 0):
        raise ValueError("圧力損失は有限の0以上の値で入力してください。")
    if not math.isfinite(R_mult) or R_mult <= 1.0:
        raise ValueError("還流倍率 R/Rm は1より大きい値にしてください。")
    if not math.isfinite(eta) or not 0 < eta <= 1:
        raise ValueError("塔効率ηは0より大きく1以下で入力してください。")
    if t1_mode not in ("dew", "bubble"):
        raise ValueError(f"塔頂温度の解法が不正です: {t1_mode!r}")
    if split_mode not in ("manual", "auto"):
        raise ValueError(f"分配調整モードが不正です: {split_mode!r}")

    trace = []
    trace.append(
        f"入力: TF={TF:.4f} K ({kelvin_to_celsius(TF):.2f} ℃), "
        f"TR={TR:.4f} K ({kelvin_to_celsius(TR):.2f} ℃), "
        f"ΔP_pipe={dP_pipe:g} kPa, ΔP_tray={dP_tray:g} kPa, "
        f"R/Rm={R_mult:g}, η={eta:g}, "
        f"塔頂温度の解法={'露点型（資料）' if t1_mode == 'dew' else '泡点型'}, "
        f"分配調整={'自動（Fenske整合）' if split_mode == 'auto' else '手動（入力値）'}"
    )
    trace.append(
        "原料流量 [kmol/h]: "
        + ", ".join(f"{c.name}={c.F:g}" for c in comps)
    )
    trace.append(
        "分配（入力）留出 d [kmol/h]: "
        + ", ".join(f"{c.name}={v:.6f}" for c, v in zip(comps, d_flow))
        + " / 缶出 b [kmol/h]: "
        + ", ".join(f"{c.name}={v:.6f}" for c, v in zip(comps, b_flow))
    )

    split_history = []
    if split_mode == "auto":
        d_flow, b_flow, split_history = adjust_split_fenske(
            comps, d_flow, b_flow, TR, dP_pipe, dP_tray, t1_mode=t1_mode
        )
        for h in split_history:
            trace.append(
                f"分配自動調整 反復{h['iteration']}: D={h['D']:.6f}, B={h['B']:.6f} kmol/h, "
                f"PR={h['PR']:.4f}, P1={h['P1']:.4f}, PW={h['PW']:.4f} kPa, "
                f"T1={h['T1']:.4f} K, TW={h['TW']:.4f} K, Sm(キー)={h['Sm']:.6f}, "
                f"最大変化={h['max_change']:.3e} kmol/h, "
                "d=[" + ", ".join(f"{v:.6f}" for v in h["d_flow"]) + "]"
            )
        trace.append(
            "分配（自動調整後）留出 d [kmol/h]: "
            + ", ".join(f"{c.name}={v:.6f}" for c, v in zip(comps, d_flow))
            + " / 缶出 b [kmol/h]: "
            + ", ".join(f"{c.name}={v:.6f}" for c, v in zip(comps, b_flow))
        )

    for comp, d, b in zip(comps, d_flow, b_flow):
        if not all(math.isfinite(v) for v in (comp.F, d, b)):
            raise ValueError(f"{comp.name}: 流量に非有限値があります。")
        if comp.F < 0 or d < 0 or b < 0:
            raise ValueError(f"{comp.name}: 流量は0以上で入力してください。")
        tol = 1e-6 * max(1.0, comp.F)
        if abs((d + b) - comp.F) > tol:
            raise ValueError(
                f"{comp.name}: 物質収支が一致しません。"
                f" F={comp.F:.8g}, d+b={d+b:.8g}"
            )

    F_tot = sum(c.F for c in comps)
    D, B = sum(d_flow), sum(b_flow)
    if F_tot <= 0 or D <= 0 or B <= 0:
        raise ValueError("原料・留出・缶出の合計流量はすべて正である必要があります。")

    zF = [c.F / F_tot for c in comps]
    xD = [d / D for d in d_flow]
    xB = [b / B for b in b_flow]
    spec_ok = (xD[1] >= 0.985) and ((xB[2] + xB[3]) >= 0.980)

    # Receiver is a saturated liquid at TR; pressure losses are added upward.
    PR = sum(x * psat_kpa(c, TR) for c, x in zip(comps, xD))
    P1 = PR + dP_pipe
    PW = P1 + dP_tray
    T1 = top_stage_temperature(comps, xD, P1, t1_mode)
    TW = bubble_point_temperature(comps, xB, PW)
    PF = 0.5 * (P1 + PW)
    trace.append(
        "PR = Σ xD_i p_i(TR) = "
        + " + ".join(f"{x:.6f}×{psat_kpa(c, TR):.3f}" for c, x in zip(comps, xD))
        + f" = {PR:.4f} kPa"
    )
    trace.append(f"P1 = PR + ΔP_pipe = {PR:.4f} + {dP_pipe:g} = {P1:.4f} kPa")
    trace.append(f"PW = P1 + ΔP_tray = {P1:.4f} + {dP_tray:g} = {PW:.4f} kPa")
    if t1_mode == "dew":
        check = sum(P1 * x / psat_kpa(c, T1) for c, x in zip(comps, xD))
        trace.append(
            f"T1（露点型）: Σ P1 xD_i/p_i(T1) = 1 を解いて T1 = {T1:.4f} K"
            f"（検算: 左辺 = {check:.8f}）"
        )
    else:
        check = sum(x * psat_kpa(c, T1) for c, x in zip(comps, xD)) / P1
        trace.append(
            f"T1（泡点型）: Σ xD_i p_i(T1)/P1 = 1 を解いて T1 = {T1:.4f} K"
            f"（検算: 左辺 = {check:.8f}）"
        )
    check_w = sum(x * psat_kpa(c, TW) for c, x in zip(comps, xB)) / PW
    trace.append(
        f"TW（泡点）: Σ xB_i p_i(TW)/PW = 1 を解いて TW = {TW:.4f} K"
        f"（検算: 左辺 = {check_w:.8f}）"
    )
    trace.append(f"PF = (P1 + PW)/2 = ({P1:.4f} + {PW:.4f})/2 = {PF:.4f} kPa")
    trace.append(
        f"仕様判定: 留出プロパン xD = {xD[1]:.6f}（≧0.985: "
        f"{'OK' if xD[1] >= 0.985 else 'NG'}）, "
        f"缶出全ブタン xB = {xB[2] + xB[3]:.6f}（≧0.980: "
        f"{'OK' if xB[2] + xB[3] >= 0.980 else 'NG'}）"
    )

    # Fenske: all ordered pairs are evaluated; the selected key pair is used
    # for the shortcut design result.
    pairs = fenske_all_pairs(comps, d_flow, b_flow, T1, TW)
    pair_dict = dict(pairs)
    key_pair = f"{LIGHT_KEY_NO}-{HEAVY_KEY_NO}"
    Sm = pair_dict.get(key_pair, float("nan"))
    if not math.isfinite(Sm) or Sm <= 1.0:
        raise RuntimeError(
            f"Fenskeキー成分({key_pair})のSmを計算できません。"
            "キー成分の留出・缶出流量がすべて正か確認してください。"
        )
    Nm = Sm - 1.0
    trace.append(
        f"Fenske（キー {LIGHT_KEY_NO}-{HEAVY_KEY_NO}）: Sm = {Sm:.6f}, "
        f"Nm = Sm - 1 = {Nm:.6f}; 全ペア: "
        + "; ".join(f"{k}={v:.4f}" if math.isfinite(v) else f"{k}=—"
                    for k, v in pairs)
    )

    # Flash and Underwood.
    q, K, q_func = solve_q_flash(comps, zF, PF, TF)
    alphas, g_func, roots, rms, Rm = underwood_solve(
        comps, zF, xD, q, TF,
        light_key_no=LIGHT_KEY_NO,
        heavy_key_no=HEAVY_KEY_NO,
    )
    R = R_mult * Rm
    trace.append(
        f"フラッシュ: PF={PF:.4f} kPa, TF={TF:.4f} K, "
        "K_i=[" + ", ".join(f"{v:.6f}" for v in K) + f"], q = {q:.8f}"
    )
    trace.append(
        "Underwood: αF1i=["
        + ", ".join(f"{v:.6f}" for v in alphas)
        + "], kの根=["
        + ", ".join(f"{v:.8f}" for v in roots)
        + "], Rm(k)=["
        + ", ".join(f"{v:.8f}" for v in rms)
        + f"], Rm（平均）= {Rm:.8f}, R = {R_mult:g}×Rm = {R:.8f}"
    )

    # Gilliland / Molokanov stage estimate.
    X = (R - Rm) / (R + 1.0)
    Y = molokanov_Y(X)
    S = (Sm + Y) / (1.0 - Y)
    N = S - 1.0
    N_actual = math.ceil(N / eta)
    trace.append(
        f"Gilliland/Molokanov: X=(R-Rm)/(R+1) = {X:.8f}, Y = {Y:.8f}, "
        f"S=(Sm+Y)/(1-Y) = {S:.6f}, N=S-1 = {N:.6f}, "
        f"実段数=ceil(N/η)=ceil({N:.6f}/{eta:g}) = {N_actual} 段"
    )

    # Feed flash phases.
    xF = [zi / (q + (1.0 - q) * ki) for zi, ki in zip(zF, K)]
    xF_sum = sum(xF)
    if not math.isclose(xF_sum, 1.0, rel_tol=0.0, abs_tol=1e-7):
        raise RuntimeError(f"フラッシュ後の液組成の合計が1になりません: {xF_sum:.12g}")
    F_liquid = q * F_tot
    F_vapor = (1.0 - q) * F_tot
    feed_liquid_flow = [x * F_liquid for x in xF]
    if F_vapor > 1e-10 * max(1.0, F_tot):
        yF = [ki * xi for ki, xi in zip(K, xF)]
        yF_sum = sum(yF)
        if not math.isclose(yF_sum, 1.0, rel_tol=0.0, abs_tol=1e-7):
            raise RuntimeError(f"フラッシュ後の気相組成の合計が1になりません: {yF_sum:.12g}")
    else:
        # A zero-flow vapor phase has no physically defined composition.
        yF = [0.0 for _ in K]
    feed_vapor_flow = [y * F_vapor for y in yF]

    # Fenske/Molokanov feed-stage estimate as taught in the supplied handout.
    # It is not defined when the feed has no liquid phase (q=0).
    if F_liquid > 1e-10 * max(1.0, F_tot):
        feed_pairs = fenske_all_pairs(comps, d_flow, feed_liquid_flow, T1, TF)
        feed_pair_dict = dict(feed_pairs)
        NmF = feed_pair_dict.get(key_pair, float("nan"))
        if not math.isfinite(NmF) or NmF <= 0:
            NmF = NF = NF_actual = None
        else:
            NF = (NmF + Y) / (1.0 - Y)
            NF_actual = math.ceil(NF / eta)
    else:
        feed_pairs = [(f"{key_pair}", float("nan"))]
        NmF = NF = NF_actual = None
    trace.append(
        f"原料供給段（Molokanov法）: NmF = {NmF}, NF = {NF}, "
        f"実供給段 = {NF_actual}"
        if NmF is not None else
        "原料供給段（Molokanov法）: 液相供給がほぼ0のため適用不可"
    )

    # Kirkbride is a separate empirical estimate; do not silently replace the
    # handout's Fenske/Molokanov feed-stage estimate with it.
    try:
        kirkbride = kirkbride_feed_location(
            comps, [c.F for c in comps], d_flow, b_flow,
            F_tot, D, B, N,
        )
        kirkbride_error = None
    except (ValueError, ZeroDivisionError, OverflowError) as exc:
        kirkbride = None
        kirkbride_error = str(exc)

    # Pseudo-binary McCabe-Thiele illustration for the selected key pair.
    try:
        mccabe = mccabe_thiele_data(
            comps, [c.F for c in comps], d_flow, b_flow,
            xD, xB, q, R, T1, TW,
        )
        mccabe_error = None
    except (ValueError, RuntimeError, ZeroDivisionError, OverflowError) as exc:
        mccabe = None
        mccabe_error = str(exc)

    # Antoine data at receiver, feed, top and bottom temperatures.
    p_receiver = [psat_kpa(c, TR) for c in comps]
    p_feed = [psat_kpa(c, TF) for c in comps]
    p_top = [psat_kpa(c, T1) for c in comps]
    p_bottom = [psat_kpa(c, TW) for c in comps]
    alpha_feed = [p_feed[0] / p for p in p_feed]

    antoine_warnings = []
    for comp, temp_label, temp in (
        (c, label, value)
        for c in comps
        for label, value in (("レシーバー", TR), ("原料", TF), ("塔頂", T1), ("塔底", TW))
    ):
        t_range = ANTOINE_T_RANGES.get(comp.no)
        if t_range and not (t_range[0] <= temp <= t_range[1]):
            antoine_warnings.append(
                f"{comp.name}: {temp_label}温度 {temp:.2f} K は資料記載範囲 "
                f"{t_range[0]:.0f}～{t_range[1]:.0f} K の外（外挿）"
            )

    res = {
        "case": case_name,
        "F_tot": F_tot, "D": D, "B": B,
        "zF": zF, "xD": xD, "xB": xB,
        "xD_C3": xD[1], "xB_C4tot": xB[2] + xB[3], "spec_ok": spec_ok,
        "TF": TF, "TR": TR, "PR": PR, "P1": P1, "PF": PF, "PW": PW,
        "T1": T1, "TW": TW,
        "Sm_2_4": Sm, "Nm": Nm,
        "q": q, "K": K, "Rm": Rm, "Rm_roots": rms,
        "R": R, "R_mult": R_mult, "eta": eta,
        "X": X, "Y": Y, "S": S, "N": N, "N_actual": N_actual,
        "F_liquid": F_liquid, "F_vapor": F_vapor,
        "xF": xF, "yF": yF,
        "feed_liquid_flow": feed_liquid_flow,
        "feed_vapor_flow": feed_vapor_flow,
        "NmF": NmF, "NF": NF, "NF_actual": NF_actual,
        "kirkbride": kirkbride, "kirkbride_error": kirkbride_error,
        "mccabe": mccabe, "mccabe_error": mccabe_error,
        "p_receiver": p_receiver, "p_feed": p_feed,
        "p_top": p_top, "p_bottom": p_bottom,
        "alpha_feed": alpha_feed,
        "antoine_warnings": antoine_warnings,
        "t1_mode": t1_mode, "split_mode": split_mode,
        "legend_outside": legend_outside,
        "d_flow": list(d_flow), "b_flow": list(b_flow),
        "split_history": split_history, "trace": trace,
        "fenske_pairs": "; ".join(f"{k}:{v:.4f}" for k, v in pairs),
        "feed_fenske_pairs": "; ".join(f"{k}:{v:.4f}" for k, v in feed_pairs),
        "roots": roots,
        "alphas": alphas,
        # Functions are used only by the diagnostic plot; omit them from CSV.
        "q_func": q_func,
        "g_func": g_func,
    }

    if plot:
        save_plot_files(case_name, res, out_dir)
    return res

def parse_opt_float(s: str):
    s = s.strip()
    return None if s == "" else float(s)


def read_float_or_default(raw: str, default: float, label: str) -> float:
    value = parse_opt_float(raw)
    if value is None:
        return default
    if not math.isfinite(value):
        raise ValueError(f"{label}には有限の数値を入力してください。")
    return value


def format_calculation_report(res, comps):
    lines = []
    lines.append(f"【計算ケース】{res['case']}")
    lines.append(
        f"塔頂温度T1の解法：{'露点型（資料）Σ P1 xDi/p1i(T1)=1' if res.get('t1_mode', 'dew') == 'dew' else '泡点型 Σ xDi p_i(T1)/P1=1'}"
        f" / 分配調整：{'自動（Fenske整合）' if res.get('split_mode') == 'auto' else '手動（入力値）'}"
    )
    lines.append(
        f"温度換算：0 ℃ = {KELVIN_OFFSET} K（絶対零度 -{KELVIN_OFFSET} ℃）; "
        f"TF={res['TF']:.4f} K ({kelvin_to_celsius(res['TF']):.2f} ℃), "
        f"TR={res['TR']:.4f} K ({kelvin_to_celsius(res['TR']):.2f} ℃)"
    )
    if res.get("split_history"):
        lines.append("分配自動調整の反復履歴（キー成分の分配は固定、非キー成分を再分配）：")
        for h in res["split_history"]:
            lines.append(
                f"  反復{h['iteration']}: D={h['D']:.6f}, B={h['B']:.6f} kmol/h, "
                f"PR={h['PR']:.4f}, P1={h['P1']:.4f}, PW={h['PW']:.4f} kPa, "
                f"T1={h['T1']:.4f} K, TW={h['TW']:.4f} K, Sm={h['Sm']:.6f}, "
                f"最大変化={h['max_change']:.3e}, "
                "d=[" + ", ".join(f"{v:.6f}" for v in h["d_flow"]) + "]"
            )
    lines.append("")
    lines.append("[1] 原料・製品の物質収支")
    lines.append(f"F = {res['F_tot']:.8f} kmol/h")
    lines.append(f"D = {res['D']:.8f} kmol/h, B = {res['B']:.8f} kmol/h")
    lines.append(f"F - D - B = {res['F_tot'] - res['D'] - res['B']:.3e} kmol/h")
    lines.append("成分       原料F       留出d       缶出b       xD          xB")
    d_flow = res.get("d_flow") or res.get("_distillate_flow") or [0.0] * len(comps)
    b_flow = res.get("b_flow") or res.get("_bottoms_flow") or [0.0] * len(comps)
    for i, c in enumerate(comps):
        lines.append(
            f"{c.name:<9} {c.F:>10.5f} {d_flow[i]:>10.5f} {b_flow[i]:>10.5f} "
            f"{res['xD'][i]:>10.7f} {res['xB'][i]:>10.7f}"
        )
    lines.append(
        f"仕様判定：留出プロパン xD={res['xD_C3']:.6f}（≧0.985）, "
        f"缶出全ブタン xB={res['xB_C4tot']:.6f}（≧0.980）→ "
        f"{'OK' if res['spec_ok'] else 'NG'}"
    )
    lines.append("")

    lines.append("[2] Antoine式：蒸気圧")
    lines.append("ln(p[Pa]) = A - B/(C + T[K]);  p[kPa] = exp(A - B/(C+T))/1000")
    lines.append(
        f"評価温度：TR={res['TR']:.5f} K, TF={res['TF']:.5f} K, "
        f"T1={res['T1']:.5f} K, TW={res['TW']:.5f} K"
    )
    lines.append("成分       A           B           C          p(TR)      p(TF)      p(T1)      p(TW)       KF       αF1")
    for i, c in enumerate(comps):
        lines.append(
            f"{c.name:<9} {c.A:>9.4f} {c.B:>11.3f} {c.C:>9.3f} "
            f"{res['p_receiver'][i]:>10.3f} {res['p_feed'][i]:>10.3f} "
            f"{res['p_top'][i]:>10.3f} {res['p_bottom'][i]:>10.3f} "
            f"{res['K'][i]:>9.5f} {res['alpha_feed'][i]:>9.5f}"
        )
    if res["antoine_warnings"]:
        lines.append("注意：資料に記載されたAntoine温度範囲外での評価（外挿）があります。")
        lines.extend(f"  - {warning}" for warning in res["antoine_warnings"])
    lines.append("")

    lines.append("[3] 圧力・温度の決定")
    lines.append(f"PR = Σ(xD_i p_sat,i(TR)) = {res['PR']:.6f} kPa")
    lines.append(f"P1 = PR + ΔP_pipe = {res['P1']:.6f} kPa")
    lines.append(f"PW = P1 + ΔP_tray,total = {res['PW']:.6f} kPa")
    lines.append(f"PF = (P1 + PW)/2 = {res['PF']:.6f} kPa")
    if res.get("t1_mode", "dew") == "dew":
        lines.append(f"塔頂（露点型・資料）：Σ(P1 xD_i/p_sat,i(T1)) = 1 → T1 = {res['T1']:.6f} K")
    else:
        lines.append(f"塔頂（泡点型）：Σ(xD_i p_sat,i(T1))/P1 = 1 → T1 = {res['T1']:.6f} K")
    lines.append(f"塔底：Σ(xB_i p_sat,i(TW))/PW = 1 → TW = {res['TW']:.6f} K")
    lines.append("")

    lines.append("[4] Fenske式：最小理論段数")
    lines.append("Sm = ln[(D_LK/D_HK)(B_HK/B_LK)] / ln(αav);  Nm = Sm - 1")
    lk_i = next(i for i, c in enumerate(comps) if c.no == LIGHT_KEY_NO)
    hk_i = next(i for i, c in enumerate(comps) if c.no == HEAVY_KEY_NO)
    alpha_top = res['p_top'][lk_i] / res['p_top'][hk_i]
    alpha_bottom = res['p_bottom'][lk_i] / res['p_bottom'][hk_i]
    alpha_av = math.sqrt(alpha_top * alpha_bottom)
    lines.append(
        f"キー成分：LK={comps[lk_i].name}, HK={comps[hk_i].name}; "
        f"αtop={alpha_top:.8f}, αbottom={alpha_bottom:.8f}, αav={alpha_av:.8f}"
    )
    lines.append(f"Sm = {res['Sm_2_4']:.8f}; Nm = {res['Nm']:.8f}")
    lines.append("全成分ペアのSm：")
    lines.extend(f"  {pair}" for pair in res['fenske_pairs'].split('; '))
    lines.append("")

    lines.append("[5] フラッシュ計算")
    lines.append("xFi = zFi / [q + (1-q)KFi];  ΣxFi = 1")
    lines.append(f"q = {res['q']:.10f}; FL=qF={res['F_liquid']:.8f} kmol/h")
    lines.append(f"FV=(1-q)F={res['F_vapor']:.8f} kmol/h")
    lines.append("成分       zF          KF          xF          yF       液流量      蒸気流量")
    for i, c in enumerate(comps):
        lines.append(
            f"{c.name:<9} {res['zF'][i]:>10.7f} {res['K'][i]:>10.6f} "
            f"{res['xF'][i]:>10.7f} {res['yF'][i]:>10.7f} "
            f"{res['feed_liquid_flow'][i]:>10.5f} {res['feed_vapor_flow'][i]:>10.5f}"
        )
    lines.append("")

    lines.append("[6] Underwood式：最小還流比")
    lines.append("g(k)=Σ[zFi/(k-αF1i)]-(1-q)/k = 0")
    lines.append("Rm(k)=k Σ[xDi/(k-αF1i)] - 1")
    lines.append("成分       αF1i")
    for c, alpha in zip(comps, res['alphas']):
        lines.append(f"{c.name:<9} {alpha:.8f}")
    for j, (root, rm) in enumerate(zip(res['roots'], res['Rm_roots']), start=1):
        lines.append(f"根{j}: k={root:.10f} → Rm({j})={rm:.10f}")
    lines.append(f"採用Rm = 根から得たRmの算術平均 = {res['Rm']:.10f}")
    lines.append(f"R = {res['R_mult']:.6f} Rm = {res['R']:.10f}")
    lines.append("")

    lines.append("[7] Gilliland / Molokanov相関：理論段数")
    lines.append("X=(R-Rm)/(R+1)")
    lines.append("Y=1-exp{[(1+54.4X)/(11+117.2X)] [(X-1)/√X]}")
    lines.append("Y=(S-Sm)/(S+1);  S=(Sm+Y)/(1-Y);  N=S-1")
    lines.append(f"X={res['X']:.10f}, Y={res['Y']:.10f}, S={res['S']:.8f}")
    lines.append(f"N={res['N']:.8f}; N_actual=ceil(N/η)={res['N_actual']} 段 (η={res['eta']:.4f})")
    lines.append("")

    lines.append("[8] Kirkbride式：供給段位置の別推算法")
    lines.append("NR/NS = [(B/D)(zHK,F/zLK,F)(xLK,B/xHK,D)^2]^0.206")
    kr = res['kirkbride']
    if kr is None:
        lines.append("この条件ではKirkbride式を評価できません：" + res.get("kirkbride_error", "入力を確認してください"))
    else:
        lines.append(f"括弧内={kr['bracket']:.8f}; NR/NS={kr['ratio']:.8f}")
        lines.append(f"理論段数配分：精留部 NR={kr['N_rectifying']:.5f}, 回収部 NS={kr['N_stripping']:.5f}")
        lines.append(f"塔頂からの供給段位置の概算：第{kr['feed_stage_from_top']}理論段付近")
    lines.append("※Kirkbride式は経験相関です。次項の資料記載Molokanov法による推算とは別の値です。")
    lines.append("")

    lines.append("[9] 資料記載のMolokanov法による原料供給段")
    lines.append("NmF：塔頂～原料供給段のFenske最小段数")
    if res["NmF"] is None:
        lines.append("フラッシュ後の液相流量がほぼ0のため、液相基準の供給段Fenske計算は適用できません。")
    else:
        lines.append(f"NmF={res['NmF']:.8f}; NF=(NmF+Y)/(1-Y)={res['NF']:.8f}")
        lines.append(f"NF_actual=ceil(NF/η)={res['NF_actual']} 段")
    lines.append("塔頂～原料供給段の全成分ペア：")
    lines.extend(f"  {pair}" for pair in res['feed_fenske_pairs'].split('; '))
    lines.append("")

    lines.append("[10] McCabe–Thiele法：キー成分の擬二成分近似")
    lines.append("x = nLK/(nLK+nHK), yも同じキー成分基準。αを塔頂・塔底の幾何平均で一定と近似。")
    mt = res['mccabe']
    if mt is None:
        lines.append("作図を生成できません：" + res.get("mccabe_error", "キー成分条件を確認してください"))
    else:
        lines.append(f"xD={mt['xD']:.8f}, xB={mt['xB']:.8f}, zF={mt['zF']:.8f}")
        lines.append(f"αtop={mt['alpha_top']:.8f}, αbottom={mt['alpha_bottom']:.8f}, αav={mt['alpha_av']:.8f}")
        lines.append(f"精留部操作線：y={mt['m_rect']:.8f}x+{mt['b_rect']:.8f}")
        lines.append(f"回収部操作線：y={mt['m_strip']:.8f}x+({mt['b_strip']:.8f})")
        if mt['qline']['vertical']:
            lines.append(f"q線：x={mt['qline']['x']:.8f}")
        else:
            lines.append(f"q線：y={mt['qline']['m']:.8f}x+({mt['qline']['b']:.8f})")
        lines.append(f"q線と精留部操作線の交点：(xq,yq)=({mt['xq']:.8f}, {mt['yq']:.8f})")
        lines.append(f"階段作図段数={mt['stages']} 段（全縮器を除き、再沸器側接触を含む近似）")
    lines.append("※多成分系をキー2成分に縮約した図であり、Fenske-Underwood-Gilliland法の段数を置き換える厳密計算ではありません。")
    lines.append("")
    lines.append("[11] 計算トレース（入力・式・代入した数値の記録）")
    lines.extend(f"  {line}" for line in res.get("trace", []))
    return "\n".join(lines)


class DistillationGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("多成分蒸留塔 設計ツール (設計計算・可視化版)")
        self.geometry("1180x900")
        self.minsize(960, 720)
        self.out_dir = Path(__file__).resolve().parent
        self.last_result = None
        self._build_ui()

    def _build_ui(self):
        pad = {"padx": 6, "pady": 4}

        cond = ttk.LabelFrame(self, text="運転条件（空白は既定値）")
        cond.pack(fill="x", padx=10, pady=7)
        self.vars = {
            "case": tk.StringVar(value="BaseCase"),
            "TF": tk.StringVar(value=f"{celsius_to_kelvin(67.0):.2f}"),
            "TR": tk.StringVar(value=f"{celsius_to_kelvin(50.0):.2f}"),
            "dP_pipe": tk.StringVar(value="73.0"),
            "dP_tray": tk.StringVar(value="47.0"),
            "R_mult": tk.StringVar(value="1.5"),
            "eta": tk.StringVar(value="0.8"),
        }
        items = [
            ("ケース名", "case"), ("原料温度 TF [K]", "TF"),
            ("レシーバー温度 TR [K]", "TR"), ("配管圧損 [kPa]", "dP_pipe"),
            ("全トレー圧損 [kPa]", "dP_tray"), ("還流倍率 R/Rm", "R_mult"),
            ("塔効率 η", "eta"),
        ]
        for idx, (label, key) in enumerate(items):
            row, col = divmod(idx, 4)
            ttk.Label(cond, text=label).grid(row=row * 2, column=col, sticky="w", **pad)
            ttk.Entry(cond, textvariable=self.vars[key], width=16).grid(
                row=row * 2 + 1, column=col, sticky="ew", **pad
            )
        for col in range(4):
            cond.columnconfigure(col, weight=1)

        opt = ttk.LabelFrame(self, text="計算・表示オプション")
        opt.pack(fill="x", padx=10, pady=6)
        self.t1_mode_var = tk.StringVar(value="露点型（資料）")
        self.split_mode_var = tk.StringVar(value="手動（入力値）")
        self.legend_outside_var = tk.BooleanVar(value=True)
        ttk.Label(opt, text="塔頂温度T1の解法").grid(row=0, column=0, sticky="w", **pad)
        ttk.Combobox(opt, textvariable=self.t1_mode_var, state="readonly",
                     values=["露点型（資料）", "泡点型"], width=16).grid(
            row=1, column=0, sticky="ew", **pad)
        ttk.Label(opt, text="成分分配の調整").grid(row=0, column=1, sticky="w", **pad)
        ttk.Combobox(opt, textvariable=self.split_mode_var, state="readonly",
                     values=["手動（入力値）", "自動（Fenske整合）"], width=20).grid(
            row=1, column=1, sticky="ew", **pad)
        ttk.Checkbutton(opt, text="凡例をプロット領域の外に表示",
                        variable=self.legend_outside_var).grid(
            row=1, column=2, sticky="w", **pad)
        ttk.Label(opt, text="グラフはモノクロ表示（線種・マーカーで区別）").grid(
            row=1, column=3, sticky="w", **pad)
        for col in range(4):
            opt.columnconfigure(col, weight=1)

        tbl = ttk.LabelFrame(self, text="成分流量 [kmol/h]（留出・缶出は空白で自動計算）")
        tbl.pack(fill="x", padx=10, pady=6)
        headers = ["No", "成分", "流入 F", "留出 d", "缶出 b"]
        for c_idx, header in enumerate(headers):
            ttk.Label(tbl, text=header, font=("TkDefaultFont", 9, "bold")).grid(
                row=0, column=c_idx, **pad
            )
        self.f_vars, self.d_vars, self.b_vars = [], [], []
        for i, comp in enumerate(BASE_COMPS):
            row = i + 1
            ttk.Label(tbl, text=str(comp.no)).grid(row=row, column=0, **pad)
            ttk.Label(tbl, text=comp.name).grid(row=row, column=1, **pad)
            fv = tk.StringVar(value=str(comp.F))
            dv = tk.StringVar(value="")
            bv = tk.StringVar(value="")
            ttk.Entry(tbl, textvariable=fv, width=14).grid(row=row, column=2, **pad)
            ttk.Entry(tbl, textvariable=dv, width=14).grid(row=row, column=3, **pad)
            ttk.Entry(tbl, textvariable=bv, width=14).grid(row=row, column=4, **pad)
            self.f_vars.append(fv)
            self.d_vars.append(dv)
            self.b_vars.append(bv)

        buttons = ttk.Frame(self)
        buttons.pack(fill="x", padx=10, pady=3)
        ttk.Button(buttons, text="計算実行", command=lambda: self.execute(save_graphs=False)).pack(side="left", padx=4)
        ttk.Button(buttons, text="計算＋グラフ保存", command=lambda: self.execute(save_graphs=True)).pack(side="left", padx=4)
        ttk.Button(buttons, text="留出/缶出をクリア", command=self.clear_db).pack(side="left", padx=4)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=8)

        self.summary_tab = ttk.Frame(self.notebook)
        self.process_tab = ttk.Frame(self.notebook)
        self.stream_tab = ttk.Frame(self.notebook)
        self.mccabe_tab = ttk.Frame(self.notebook)
        self.profile_tab = ttk.Frame(self.notebook)
        self.diagnostic_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.summary_tab, text="設計結果")
        self.notebook.add(self.process_tab, text="計算過程（式・数値）")
        self.notebook.add(self.stream_tab, text="流れ・組成")
        self.notebook.add(self.mccabe_tab, text="McCabe–Thiele図")
        self.notebook.add(self.profile_tab, text="温度・圧力（第二軸）")
        self.notebook.add(self.diagnostic_tab, text="計算診断グラフ")

        self.summary_text = self._make_text(self.summary_tab)
        self.process_text = self._make_text(self.process_tab)
        self._build_stream_tables()
        self.mccabe_canvas = None
        self.profile_canvas = None
        self.diagnostic_canvas = None
        ttk.Label(self.mccabe_tab, text="計算実行後にMcCabe–Thiele図を表示します。", anchor="center").pack(fill="both", expand=True)
        ttk.Label(self.profile_tab, text="計算実行後に温度・圧力の第二軸グラフを表示します。", anchor="center").pack(fill="both", expand=True)
        ttk.Label(self.diagnostic_tab, text="計算実行後にフラッシュ・Underwood診断グラフを表示します。", anchor="center").pack(fill="both", expand=True)

    def _make_text(self, parent):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        widget = tk.Text(frame, wrap="word", font=("Consolas", 10), undo=False)
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=widget.yview)
        widget.configure(yscrollcommand=scrollbar.set)
        widget.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return widget

    def _build_stream_tables(self):
        outer = ttk.Frame(self.stream_tab)
        outer.pack(fill="both", expand=True, padx=8, pady=8)
        state_box = ttk.LabelFrame(outer, text="流れの状態")
        state_box.pack(fill="x", expand=False, pady=(0, 8))
        state_cols = ("stream", "temperature", "pressure", "flow", "phase")
        self.state_tree = ttk.Treeview(state_box, columns=state_cols, show="headings", height=6)
        state_headers = {
            "stream": "流れ", "temperature": "温度 [K]", "pressure": "圧力 [kPa]",
            "flow": "全流量 [kmol/h]", "phase": "状態・備考",
        }
        for col in state_cols:
            self.state_tree.heading(col, text=state_headers[col])
            self.state_tree.column(col, width=145 if col != "phase" else 300, anchor="center")
        state_scroll = ttk.Scrollbar(state_box, orient="vertical", command=self.state_tree.yview)
        self.state_tree.configure(yscrollcommand=state_scroll.set)
        self.state_tree.pack(side="left", fill="x", expand=True)
        state_scroll.pack(side="right", fill="y")

        comp_box = ttk.LabelFrame(outer, text="成分別流量・モル分率")
        comp_box.pack(fill="both", expand=True)
        comp_cols = ("stream", "component", "component_flow", "mole_fraction")
        self.comp_tree = ttk.Treeview(comp_box, columns=comp_cols, show="headings", height=16)
        comp_headers = {
            "stream": "流れ", "component": "成分", "component_flow": "成分流量 [kmol/h]",
            "mole_fraction": "モル分率",
        }
        for col in comp_cols:
            self.comp_tree.heading(col, text=comp_headers[col])
            self.comp_tree.column(col, width=210, anchor="center")
        comp_scroll = ttk.Scrollbar(comp_box, orient="vertical", command=self.comp_tree.yview)
        self.comp_tree.configure(yscrollcommand=comp_scroll.set)
        self.comp_tree.pack(side="left", fill="both", expand=True)
        comp_scroll.pack(side="right", fill="y")

    def _replace_figure(self, parent, fig, old_canvas):
        for child in parent.winfo_children():
            child.destroy()
        canvas = FigureCanvasTkAgg(fig, master=parent)
        widget = canvas.get_tk_widget()
        widget.pack(fill="both", expand=True)

        # Keep the figure canvas synchronized with the actual tab size.  The
        # McCabe axes additionally use aspect='equal', so its 0..1 x/y square
        # remains square in both windowed and full-screen layouts.
        resize_state = {"last": None}
        def _on_canvas_configure(event):
            width = max(480, int(event.width))
            height = max(360, int(event.height))
            size = (width, height)
            if resize_state["last"] == size:
                return
            resize_state["last"] = size
            dpi = fig.get_dpi()
            fig.set_size_inches(width / dpi, height / dpi, forward=False)
            canvas.draw_idle()

        widget.bind("<Configure>", _on_canvas_configure, add="+")
        canvas.draw()
        return canvas

    def _fill_stream_tables(self, res, comps):
        for tree in (self.state_tree, self.comp_tree):
            for item in tree.get_children():
                tree.delete(item)

        streams = [
            ("原料（フラッシュ前）", res["TF"], res["PF"], res["F_tot"], "気液混合物", res["zF"], [c.F for c in comps]),
        ]
        if res["F_liquid"] > 1e-10:
            streams.append(("原料液（フラッシュ後）", res["TF"], res["PF"], res["F_liquid"], "液相", res["xF"], res["feed_liquid_flow"]))
        if res["F_vapor"] > 1e-10:
            streams.append(("原料蒸気（フラッシュ後）", res["TF"], res["PF"], res["F_vapor"], "気相", res["yF"], res["feed_vapor_flow"]))
        streams.extend([
            ("留出液", res["TR"], res["PR"], res["D"], "飽和液", res["xD"], res["_distillate_flow"]),
            ("缶出液", res["TW"], res["PW"], res["B"], "液相", res["xB"], res["_bottoms_flow"]),
        ])

        for stream_name, temperature, pressure, total_flow, phase, mole_fracs, component_flows in streams:
            self.state_tree.insert("", "end", values=(
                stream_name, f"{temperature:.4f}", f"{pressure:.4f}",
                f"{total_flow:.6f}", phase,
            ))
            for comp, flow, mole_fraction in zip(comps, component_flows, mole_fracs):
                self.comp_tree.insert("", "end", values=(
                    stream_name, comp.name, f"{flow:.8f}", f"{mole_fraction:.8f}"
                ))

    def clear_db(self):
        for dv, bv in zip(self.d_vars, self.b_vars):
            dv.set("")
            bv.set("")

    def execute(self, save_graphs=False):
        try:
            case_name = self.vars["case"].get().strip() or "Custom"
            TF = read_float_or_default(self.vars["TF"].get(), celsius_to_kelvin(67.0), "原料温度TF")
            TR = read_float_or_default(self.vars["TR"].get(), celsius_to_kelvin(50.0), "レシーバー温度TR")
            dP_pipe = read_float_or_default(self.vars["dP_pipe"].get(), 73.0, "配管圧損")
            dP_tray = read_float_or_default(self.vars["dP_tray"].get(), 47.0, "トレー圧損")
            R_mult = read_float_or_default(self.vars["R_mult"].get(), 1.5, "還流倍率")
            eta = read_float_or_default(self.vars["eta"].get(), 0.8, "塔効率")

            comps, d_flow, b_flow = [], [], []
            for i, base in enumerate(BASE_COMPS):
                F_i = read_float_or_default(self.f_vars[i].get(), base.F, f"{base.name}の原料流量")
                if F_i < 0:
                    raise ValueError(f"{base.name}: 原料流量Fは0以上で入力してください。")
                comps.append(Comp(base.no, base.name, F_i, base.A, base.B, base.C))
                di = parse_opt_float(self.d_vars[i].get())
                bi = parse_opt_float(self.b_vars[i].get())

                if di is None and bi is None:
                    di = F_i * DEFAULT_DISTILLATE_RECOVERY[i]
                    bi = F_i - di
                elif di is not None and bi is None:
                    if not math.isfinite(di) or not 0 <= di <= F_i:
                        raise ValueError(f"{base.name}: 留出流量dは0～Fの範囲で入力してください。")
                    bi = F_i - di
                elif di is None and bi is not None:
                    if not math.isfinite(bi) or not 0 <= bi <= F_i:
                        raise ValueError(f"{base.name}: 缶出流量bは0～Fの範囲で入力してください。")
                    di = F_i - bi
                else:
                    if not math.isfinite(di) or not math.isfinite(bi) or di < 0 or bi < 0:
                        raise ValueError(f"{base.name}: 留出・缶出流量は0以上の有限値で入力してください。")
                    tol = 1e-6 * max(1.0, F_i)
                    if abs((di + bi) - F_i) > tol:
                        raise ValueError(
                            f"{base.name}: d+b=Fになっていません "
                            f"(d+b={di + bi:.8g}, F={F_i:.8g})。"
                        )
                d_flow.append(di)
                b_flow.append(bi)

            t1_mode = "dew" if self.t1_mode_var.get().startswith("露点型") else "bubble"
            split_mode = "auto" if self.split_mode_var.get().startswith("自動") else "manual"
            res = run_case(
                case_name, comps, d_flow, b_flow,
                TF=TF, TR=TR, dP_pipe=dP_pipe, dP_tray=dP_tray,
                R_mult=R_mult, eta=eta,
                t1_mode=t1_mode, split_mode=split_mode,
                legend_outside=bool(self.legend_outside_var.get()),
                plot=False, out_dir=self.out_dir,
            )
            res["_distillate_flow"] = list(res["d_flow"])
            res["_bottoms_flow"] = list(res["b_flow"])
            if split_mode == "auto":
                # Show the adjusted split in the input table for traceability.
                for dv, bv, di, bi in zip(self.d_vars, self.b_vars,
                                          res["d_flow"], res["b_flow"]):
                    dv.set(f"{di:.6f}")
                    bv.set(f"{bi:.6f}")
            self.last_result = res

            summary = [
                f"=== {res['case']} ===",
                f"塔頂温度T1の解法: {'露点型（資料）' if res['t1_mode'] == 'dew' else '泡点型'}"
                f" / 分配調整: {'自動（Fenske整合）' if res['split_mode'] == 'auto' else '手動（入力値）'}",
                f"仕様判定: {'OK' if res['spec_ok'] else 'NG'} "
                f"(留出プロパン xD={res['xD_C3']:.6f}, 缶出ブタン合計 xB={res['xB_C4tot']:.6f})",
                "",
                f"原料流量 F = {res['F_tot']:.5f} kmol/h",
                f"留出流量 D = {res['D']:.5f} kmol/h",
                f"缶出流量 B = {res['B']:.5f} kmol/h",
                f"レシーバー：T={res['TR']:.3f} K, P={res['PR']:.3f} kPa",
                f"塔頂：T={res['T1']:.3f} K, P={res['P1']:.3f} kPa",
                f"原料供給位置の代表圧力 PF={res['PF']:.3f} kPa, TF={res['TF']:.3f} K",
                f"塔底：T={res['TW']:.3f} K, P={res['PW']:.3f} kPa",
                "",
                f"Fenske：Sm={res['Sm_2_4']:.4f}, Nm={res['Nm']:.4f}",
                f"Underwood：Rm={res['Rm']:.5f}, R={res['R']:.5f}, q={res['q']:.5f}",
                f"Gilliland：X={res['X']:.5f}, Y={res['Y']:.5f}, N={res['N']:.3f}",
                f"理論段数 N={res['N']:.3f} → 実段数={res['N_actual']}段",
                (f"Kirkbride：NR/NS={res['kirkbride']['ratio']:.4f}, "
                 f"塔頂から約{res['kirkbride']['feed_stage_from_top']}理論段付近"
                 if res['kirkbride'] is not None else "Kirkbride：この条件では評価不可"),
                (f"Molokanov：NF={res['NF']:.3f} → 実供給段={res['NF_actual']}段"
                 if res['NF'] is not None else "Molokanov：供給段推算不可（液相供給なし）"),
                (f"McCabe–Thiele（擬二成分）：{res['mccabe']['stages']}段"
                 if res['mccabe'] is not None else "McCabe–Thiele：作図条件を満たさず（計算過程タブ参照）"),
                "",
                "※McCabe–ThieleとKirkbrideはキー成分近似・経験推算です。",
                "※資料記載Antoine温度範囲外での外挿が含まれる場合は計算過程タブに警告を表示します。",
            ]
            if res["antoine_warnings"]:
                summary.append("")
                summary.append("【Antoine適用温度範囲の警告】")
                summary.extend(f"・{w}" for w in res["antoine_warnings"])
            self.summary_text.delete("1.0", tk.END)
            self.summary_text.insert(tk.END, "\n".join(summary))

            self.process_text.delete("1.0", tk.END)
            self.process_text.insert(tk.END, format_calculation_report(res, comps))
            self._fill_stream_tables(res, comps)

            self.mccabe_canvas = self._replace_figure(
                self.mccabe_tab, make_mccabe_figure(res), self.mccabe_canvas
            )
            self.profile_canvas = self._replace_figure(
                self.profile_tab, make_stream_profile_figure(res), self.profile_canvas
            )
            self.diagnostic_canvas = self._replace_figure(
                self.diagnostic_tab, make_diagnostic_figure(res), self.diagnostic_canvas
            )

            csv_path = self.out_dir / "design_summary_gui_v4.csv"
            csv_res = {k: v for k, v in res.items()
                       if k not in ("q_func", "g_func", "mccabe", "kirkbride", "alphas", "_distillate_flow", "_bottoms_flow", "trace", "split_history", "d_flow", "b_flow")}
            csv_res["kirkbride_ratio"] = (res["kirkbride"]["ratio"] if res["kirkbride"] is not None else "N/A")
            csv_res["mccabe_stages"] = (res["mccabe"]["stages"] if res["mccabe"] is not None else "N/A")
            write_header = not csv_path.exists()
            with open(csv_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(csv_res.keys()))
                if write_header:
                    writer.writeheader()
                writer.writerow(csv_res)

            if save_graphs:
                paths = save_plot_files(case_name, res, self.out_dir)
                messagebox.showinfo(
                    "グラフ保存完了",
                    "以下のグラフを保存しました。\n" + "\n".join(str(p) for p in paths)
                )
            self.notebook.select(self.summary_tab)
        except Exception as exc:
            messagebox.showerror("計算エラー", str(exc))


if __name__ == "__main__":
    app = DistillationGUI()
    app.mainloop()