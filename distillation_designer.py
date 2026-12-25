import csv
from copy import copy as copy_style
import math
import re
from dataclasses import dataclass
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk, filedialog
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


FLOW_UNITS = ("kmol/h", "mol/s", "モル分率[-]")


def format_display_number(value: float, digits: int) -> str:
    """Format a UI number without changing the underlying calculation value."""
    digits = max(0, min(12, int(digits)))
    return f"{value:.{digits}f}"


def display_component_name(name: str) -> str:
    """Return a human-readable chemical formula with Unicode subscripts."""
    replacements = (
        ("iC4H10", "i-C₄H₁₀"),
        ("nC4H10", "n-C₄H₁₀"),
        ("iC5H12", "i-C₅H₁₂"),
        ("C2H6", "C₂H₆"),
        ("C3H8", "C₃H₈"),
    )
    for old, new in replacements:
        name = name.replace(old, new)
    return name


def format_display_notation(text: str) -> str:
    """Convert plain variable spellings to readable Unicode sub/superscripts.

    Tk Text and ttk.Treeview do not interpret LaTeX/MathText. Unicode glyphs
    therefore provide consistent notation in the native Windows UI.
    """
    replacements = (
        # Longest tokens first to avoid partially replacing a larger symbol.
        ("N_F,actual", "N₍F,actual₎"), ("N_R/N_S", "N₍R₎/N₍S₎"),
        ("F_total", "F₍total₎"), ("D_total", "D₍total₎"), ("W_total", "W₍total₎"),
        ("αF1i", "α₍F1ᵢ₎"),
        ("xD_i", "x₍Dᵢ₎"), ("xB_i", "x₍Bᵢ₎"),
        ("x_Di", "x₍Dᵢ₎"), ("x_Wi", "x₍Wᵢ₎"),
        ("z_Fi", "z₍Fᵢ₎"), ("x_Fi", "x₍Fᵢ₎"), ("y_Fi", "y₍Fᵢ₎"),
        ("p_Fi", "p₍Fᵢ₎"), ("K_Fi", "K₍Fᵢ₎"),
        ("zFi", "z₍Fᵢ₎"), ("xFi", "x₍Fᵢ₎"), ("yFi", "y₍Fᵢ₎"),
        ("alpha_bottom", "α₍bottom₎"), ("alpha_top", "α₍top₎"),
        ("αbottom", "α₍bottom₎"), ("αtop", "α₍top₎"),
        ("alpha_av", "αₐᵥ"), ("αav", "αₐᵥ"),
        ("KFi", "K₍Fᵢ₎"), ("αF1i", "α₍F1ᵢ₎"),
        ("xq", "x₍q₎"), ("yq", "y₍q₎"),
        ("p_sat,i", "pₛₐₜ,ᵢ"), ("p_sat", "pₛₐₜ"),
        ("N_R", "N₍R₎"), ("N_S", "N₍S₎"),
        ("NF_actual", "N₍F,actual₎"), ("N_actual", "N₍actual₎"),
        ("T_F", "T₍F₎"), ("T_R", "T₍R₎"), ("T_W", "T₍W₎"),
        ("P_R", "P₍R₎"), ("P_1", "P₁"), ("P_W", "P₍W₎"), ("P_F", "P₍F₎"),
        ("ΔP_pipe", "ΔP₍pipe₎"), ("ΔP_tray", "ΔP₍tray₎"),
        ("R_m", "Rₘ"), ("S_m", "Sₘ"), ("N_mF", "NₘF"), ("N_m", "Nₘ"),
        ("N_F", "N₍F₎"), ("R_m", "Rₘ"),
        ("F_i", "Fᵢ"), ("D_i", "Dᵢ"), ("W_i", "Wᵢ"),
        ("K_i", "Kᵢ"), ("α_i", "αᵢ"),
        ("T1", "T₁"), ("TF", "T₍F₎"), ("TR", "T₍R₎"), ("TW", "T₍W₎"),
        ("PR", "P₍R₎"), ("P1", "P₁"), ("PW", "P₍W₎"), ("PF", "P₍F₎"),
        ("Sm", "Sₘ"), ("NmF", "NₘF"), ("Nm", "Nₘ"),
        ("NF", "N₍F₎"), ("Rm", "Rₘ"),
        ("xD", "x₍D₎"), ("xB", "x₍B₎"),
        ("C2H6", "C₂H₆"), ("C3H8", "C₃H₈"),
        ("iC4H10", "i-C₄H₁₀"), ("nC4H10", "n-C₄H₁₀"),
        ("iC5H12", "i-C₅H₁₂"),
        ("^0.206", "⁰·²⁰⁶"), ("^2", "²"),
    )
    for old, new in replacements:
        text = text.replace(old, new)
    return text


def flow_to_kmol_h(value: float, unit: str, total_kmol_h=None) -> float:
    """Convert a component flow/rate input to the internal kmol/h basis."""
    if not math.isfinite(value) or value < 0:
        raise ValueError("流量・モル分率は0以上の有限値で入力してください。")
    if unit == "kmol/h":
        return value
    if unit == "mol/s":
        # 1 mol/s = 0.0036 kmol/h.
        return value * 0.0036
    if unit == "モル分率[-]":
        if total_kmol_h is None or not math.isfinite(total_kmol_h) or total_kmol_h <= 0:
            raise ValueError("モル分率入力には正の全流量[kmol/h]が必要です。")
        if value > 1.0 + 1e-10:
            raise ValueError(f"モル分率は1以下で入力してください: {value}")
        return value * total_kmol_h
    raise ValueError(f"未対応の流量単位です: {unit}")


def kmol_h_to_flow(value: float, unit: str, total_kmol_h=None) -> float:
    """Convert internal kmol/h to the selected input display basis."""
    if unit == "kmol/h":
        return value
    if unit == "mol/s":
        return value / 0.0036
    if unit == "モル分率[-]":
        if total_kmol_h is None or total_kmol_h <= 0:
            raise ValueError("モル分率への変換には正の全流量[kmol/h]が必要です。")
        return value / total_kmol_h
    raise ValueError(f"未対応の流量単位です: {unit}")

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


def fenske_zero_flow_estimates(comps, distillate_flow, bottoms_flow, Sm,
                               T_top, T_bottom,
                               heavy_key_no=HEAVY_KEY_NO,
                               zero_tol=1e-7):
    """Estimate trace product flows for non-key components entered as zero.

    For each non-key component i, solve the Fenske split relation against the
    heavy key while conserving its feed component flow:
      D_i/W_i = (D_HK/W_HK) * alpha_av(i/HK)**Sm, D_i + W_i = F_i.
    Flows at or below zero_tol are treated as zero/trace values. These are
    diagnostic estimates only; they do not overwrite the user's specified
    product flows or alter the material balance used by run_case.
    """
    index = {c.no: i for i, c in enumerate(comps)}
    if heavy_key_no not in index:
        return []
    hk = index[heavy_key_no]
    d_hk, w_hk = distillate_flow[hk], bottoms_flow[hk]
    if d_hk <= 0 or w_hk <= 0 or not math.isfinite(Sm) or Sm <= 0:
        return []

    log_key_ratio = math.log(d_hk) - math.log(w_hk)
    estimates = []
    for i, comp in enumerate(comps):
        if comp.no == heavy_key_no or comp.F <= 0:
            continue
        d_i, w_i = distillate_flow[i], bottoms_flow[i]
        zero_d = d_i <= zero_tol
        zero_w = w_i <= zero_tol
        if not (zero_d or zero_w):
            continue

        alpha_top = psat_kpa(comp, T_top) / psat_kpa(comps[hk], T_top)
        alpha_bottom = psat_kpa(comp, T_bottom) / psat_kpa(comps[hk], T_bottom)
        alpha_av = math.sqrt(alpha_top * alpha_bottom)
        if alpha_av <= 0 or not math.isfinite(alpha_av):
            continue
        log_ratio = log_key_ratio + Sm * math.log(alpha_av)
        # Stable logistic evaluation of D_i/F_i = r/(1+r).
        if log_ratio >= 0:
            frac_d = 1.0 / (1.0 + math.exp(-log_ratio))
        else:
            ratio = math.exp(log_ratio)
            frac_d = ratio / (1.0 + ratio)
        estimated_d = comp.F * frac_d
        estimated_w = comp.F - estimated_d
        zero_side = "留出液 D_i" if zero_d else "缶出液 W_i"
        estimated_flow = estimated_d if zero_d else estimated_w
        estimates.append({
            "no": comp.no, "name": comp.name, "zero_side": zero_side,
            "input_zero_flow": d_i if zero_d else w_i,
            "estimated_flow": estimated_flow,
            "estimated_d": estimated_d, "estimated_w": estimated_w,
            "alpha_av_i_hk": alpha_av, "reference_key_no": heavy_key_no,
            "Sm": Sm,
        })
    return estimates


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
    iterations = 0
    for iterations in range(1, 181):
        mid = 0.5 * (lo + hi)
        f_mid = f(mid)
        if abs(f_mid) <= 1e-13:
            # Keep the enclosing interval for a meaningful error estimate.
            lo = min(lo, mid)
            hi = max(hi, mid)
            break
        if f_mid > 0:
            lo = mid
        else:
            hi = mid
        if hi - lo <= 1e-14 * max(1.0, abs(mid)):
            break
    q = 0.5 * (lo + hi)
    f.bracket = (lo, hi)
    f.iterations = iterations
    f.interval_width = hi - lo
    f.residual = f(q)
    return q, K, f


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
    root_brackets = []
    root_iterations = []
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

        iterations = 0
        for iterations in range(1, 181):
            mid = 0.5 * (lo + hi)
            g_mid = g(mid)
            if abs(g_mid) <= 1e-12:
                # Preserve the current bracket instead of reporting zero width.
                break
            if g_lo * g_mid > 0:
                lo, g_lo = mid, g_mid
            else:
                hi = mid
            if hi - lo <= 1e-14 * max(1.0, abs(mid)):
                break
        roots.append(0.5 * (lo + hi))
        root_brackets.append((lo, hi))
        root_iterations.append(iterations)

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
    g.root_brackets = root_brackets
    g.root_iterations = root_iterations
    g.root_residuals = [g(k) for k in roots]
    g.theoretical_residuals = [
        sum(z / (k - a) for z, a in zip(zF, alphas)) - (1.0 - q) / k
        for k in roots
    ]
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
    ax.set_xlabel(r"液相キー成分モル分率 $x$ ($C_3H_8/(C_3H_8+n-C_4H_{10})$)")
    ax.set_ylabel("気相キー成分モル分率 y")
    ax.set_title(
        "McCabe–Thiele法（プロパン／n-ブタン擬二成分近似）\n"
        rf"$\alpha_{{av}}={data['alpha_av']:.4f},\ R={res['R']:.4f},\ q={res['q']:.4f}$"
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
    """Save graph files as real PNGs in the user-selected directory.

    Passing format explicitly prevents backend/temp-file suffix ambiguity and
    avoids writing into PyInstaller's temporary extraction directory.
    """
    out_dir = Path(out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_case = re.sub(r"[^0-9A-Za-zぁ-んァ-ヶ一-龠._-]+", "_", str(case_name)).strip("._")
    safe_case = safe_case or "design_case"
    figures = {
        "mccabe": make_mccabe_figure(res),
        "stream_state": make_stream_profile_figure(res),
        "diagnostics": make_diagnostic_figure(res),
    }
    paths = []
    try:
        for suffix, fig in figures.items():
            path = out_dir / f"{safe_case}_{suffix}.png"
            fig.savefig(str(path), format="png", dpi=300, bbox_inches="tight")
            if not path.is_file() or path.stat().st_size == 0:
                raise OSError(f"グラフファイルを正常に保存できませんでした: {path}")
            paths.append(path)
    finally:
        for fig in figures.values():
            fig.clear()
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
        f"塔頂温度の解法={'露点型' if t1_mode == 'dew' else '泡点型'}, "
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
    fenske_zero_estimates = fenske_zero_flow_estimates(
        comps, d_flow, b_flow, Sm, T1, TW
    )
    if fenske_zero_estimates:
        trace.append("Fenske式から逆算したゼロ流量成分の推算値（実入力は変更しない）:")
        for estimate in fenske_zero_estimates:
            trace.append(
                f"  No.{estimate['no']} {estimate['name']}: "
                f"{estimate['zero_side']}: 入力={estimate['input_zero_flow']:.8e}, "
                f"Fenske逆算={estimate['estimated_flow']:.8e} kmol/h "
                f"(推算 D_i={estimate['estimated_d']:.8e}, "
                f"W_i={estimate['estimated_w']:.8e}, "
                f"αav(i/HK)={estimate['alpha_av_i_hk']:.8g})"
            )
    else:
        trace.append("Fenskeゼロ流量推算: 対象成分なし（またはキー成分条件を満たさない）")

    # Flash and Underwood.
    q, K, q_func = solve_q_flash(comps, zF, PF, TF)
    alphas, g_func, roots, rms, Rm = underwood_solve(
        comps, zF, xD, q, TF,
        light_key_no=LIGHT_KEY_NO,
        heavy_key_no=HEAVY_KEY_NO,
    )
    R = R_mult * Rm
    p_feed_for_flash = [psat_kpa(c, TF) for c in comps]
    trace.append(f"フラッシュ代表圧力 P_F = (P1 + PW)/2 = {PF:.8f} kPa")
    trace.append(
        "原料温度での飽和蒸気圧 p_Fi = p_sat,i(T_F): "
        + ", ".join(f"{c.name}={p:.8f} kPa" for c, p in zip(comps, p_feed_for_flash))
    )
    trace.append(
        "フラッシュ平衡定数 K_Fi = p_Fi/P_F: "
        + ", ".join(f"{c.name}={k:.10f}" for c, k in zip(comps, K))
    )
    trace.append(
        f"フラッシュ収束診断：反復回数={getattr(q_func, 'iterations', 0)}, "
        f"最終区間=[{getattr(q_func, 'bracket', (q, q))[0]:.12g}, "
        f"{getattr(q_func, 'bracket', (q, q))[1]:.12g}], "
        f"区間幅={getattr(q_func, 'interval_width', 0.0):.6g}, "
        f"絶対残差={abs(q_func(q)):.6g}"
    )
    trace.append(
        f"フラッシュ関数 f(q)=Σ[z_Fi/(q+(1-q)K_Fi)]-1: "
        f"f(0)={q_func(0.0):.10g}, f(q*)={q_func(q):.10g}, "
        f"f(1)={q_func(1.0):.10g}（q=1は自明根として除外）, q*={q:.10f}"
    )
    trace.append(
        "Underwood根の収束診断："
        + "; ".join(
            f"根{j}: k={k:.12g}, g_plot(k)={g_func(k):.6g}, "
            f"g_theory(k)={g_func.theoretical_residuals[j-1]:.6g}, "
            f"区間幅={g_func.root_brackets[j-1][1]-g_func.root_brackets[j-1][0]:.6g}, "
            f"反復={g_func.root_iterations[j-1]}"
            for j, k in enumerate(roots, 1)
        )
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
        "p_receiver": p_receiver, "p_feed": p_feed, "p_Fi": p_feed,
        "p_top": p_top, "p_bottom": p_bottom,
        "alpha_feed": alpha_feed,
        "antoine_warnings": antoine_warnings,
        "t1_mode": t1_mode, "split_mode": split_mode,
        "legend_outside": legend_outside,
        "d_flow": list(d_flow), "b_flow": list(b_flow),
        "split_history": split_history, "trace": trace,
        "fenske_pairs": "; ".join(f"{k}:{v:.4f}" for k, v in pairs),
        "fenske_zero_estimates": fenske_zero_estimates,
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
        f"塔頂温度T1の解法：{'露点型 Σ P1 xDi/p1i(T1)=1' if res.get('t1_mode', 'dew') == 'dew' else '泡点型 Σ xDi p_i(T1)/P1=1'}"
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
    units = res.get("input_units", {})
    if units:
        lines.append("入力単位：" + ", ".join(f"{key}={units.get(key, 'kmol/h')}" for key in ("F", "D", "W")))
    lines.append("入力単位はストリーム別に選択可能（kmol/h、mol/s、モル分率[-]）。内部計算はすべてkmol/hに換算。")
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
        lines.append(f"塔頂（露点型）：Σ(P1 xD_i/p_sat,i(T1)) = 1 → T1 = {res['T1']:.6f} K")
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
    lines.append("Fenske式から逆算したゼロ流量成分の推算値（元の入力・物質収支は変更しない）：")
    if res.get("fenske_zero_estimates"):
        for estimate in res["fenske_zero_estimates"]:
            lines.append(
                f"  No.{estimate['no']} {estimate['name']}: "
                f"{estimate['zero_side']}: 入力={estimate['input_zero_flow']:.10e} → "
                f"Fenske逆算={estimate['estimated_flow']:.10e} kmol/h; "
                f"推算D_i={estimate['estimated_d']:.10e}, "
                f"推算W_i={estimate['estimated_w']:.10e}; "
                f"αav(i/HK)={estimate['alpha_av_i_hk']:.10g}"
            )
    else:
        lines.append("  対象成分なし")
    lines.append("  ※入力流量1e-7 kmol/h以下をゼロ/微小流量として表示。これは診断用推算値であり、製品流量の実入力値を置き換えません。")
    lines.append("")

    lines.append("[5] フラッシュ計算")
    lines.append("フラッシュ圧力：P_F = (P_1 + P_W)/2")
    lines.append(f"P_F = ({res['P1']:.8f} + {res['PW']:.8f})/2 = {res['PF']:.8f} kPa")
    lines.append("各成分の原料温度での飽和蒸気圧：p_Fi = p_sat,i(T_F)")
    lines.append("成分          p_Fi [kPa]       P_F [kPa]       K_Fi=p_Fi/P_F")
    for i, c in enumerate(comps):
        lines.append(
            f"{c.name:<12} {res['p_Fi'][i]:>14.8f} "
            f"{res['PF']:>14.8f} {res['K'][i]:>16.10f}"
        )
    lines.append("")
    lines.append("フラッシュ関数：")
    lines.append("f(q) = Σᵢ z_Fi / [q + (1-q)K_Fi] - 1 = 0")
    numeric_terms = [
        f"({res['zF'][i]:.8f})/[q+(1-q)({res['K'][i]:.8f})]"
        for i in range(len(comps))
    ]
    lines.append("数値代入：f(q) = " + " + ".join(numeric_terms) + " - 1")
    lines.append(
        f"解：q={res['q']:.10f}; f(0)={res['q_func'](0.0):.10g}; "
        f"f(q)={res['q_func'](res['q']):.10g}; "
        f"f(1)={res['q_func'](1.0):.10g}（q=1は自明根のため除外）"
    )
    q_bracket = getattr(res['q_func'], 'bracket', (res['q'], res['q']))
    lines.append(
        f"収束診断：反復={getattr(res['q_func'], 'iterations', 0)}, "
        f"最終区間=[{q_bracket[0]:.12g}, {q_bracket[1]:.12g}], "
        f"区間幅={getattr(res['q_func'], 'interval_width', 0.0):.6g}, "
        f"絶対残差={abs(res['q_func'](res['q'])):.6g}"
    )
    lines.append("x_Fi = z_Fi/[q+(1-q)K_Fi];  Σx_Fi = 1")
    lines.append(f"F_L=qF={res['F_liquid']:.8f} kmol/h")
    lines.append(f"F_V=(1-q)F={res['F_vapor']:.8f} kmol/h")
    lines.append("成分       z_Fi         K_Fi         x_Fi         y_Fi       液流量      蒸気流量")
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
        bracket = res['g_func'].root_brackets[j-1]
        lines.append(f"根{j}: k={root:.10f} → Rm({j})={rm:.10f}")
        lines.append(
            f"  収束診断：g_plot(k)={res['g_func'](root):.6g}, "
            f"g_theory(k)={res['g_func'].theoretical_residuals[j-1]:.6g}, "
            f"最終区間=[{bracket[0]:.12g}, {bracket[1]:.12g}], "
            f"区間幅={bracket[1]-bracket[0]:.6g}, "
            f"反復={res['g_func'].root_iterations[j-1]}"
        )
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
    lines.append("")

    lines.append("[12] グラフ描画に使用した関数式・描画条件")
    lines.append("(a) フラッシュ診断グラフ f(q)")
    lines.append("描画関数：f(q) = Σᵢ z_Fi/[q+(1-q)K_Fi] - 1")
    lines.append("描画範囲：0 ≤ q ≤ 1、1001点（q=j/1000, j=0,...,1000）")
    lines.append("横軸=q [-]、縦軸=f(q) [-]。q=0の水平線ではなく、f(q)=0の基準線と採用解qの垂直線を併記。")

    lines.append("(b) Underwood診断グラフ g(k)")
    lines.append("描画関数：g_plot(k) = k Σᵢ[z_Fi/(k-α_F1i)] - (1-q)")
    lines.append("根を求める式：Σᵢ[z_Fi/(k-α_F1i)] - (1-q)/k = 0")
    lines.append("両式は k ≠ 0 において同じ根を与える。グラフは上記 g_plot(k) を縦軸値として描画。")
    alpha_values = res.get("alphas", [])
    if alpha_values:
        alpha_low, alpha_high = min(alpha_values), max(alpha_values)
        alpha_pad = max(0.5, (alpha_high - alpha_low) * 0.06)
        k_low, k_high = alpha_low - alpha_pad, alpha_high + alpha_pad
        lines.append(
            f"描画範囲：{k_low:.10g} ≤ k ≤ {k_high:.10g}、1601点。 "
            f"pad=max(0.5, 0.06×(αmax-αmin))={alpha_pad:.8g}。"
        )
        lines.append("不連続点処理：|k-α_F1i|<0.025 の点、および非有限値・|g_plot(k)|≥30の点は描画しない。")
        lines.append("補助線：g_plot(k)=0、採用根k、各極k=α_F1i。")
    else:
        lines.append("相対揮発度がないため、kの描画範囲は設定されません。")

    lines.append("(c) McCabe–Thiele擬二成分グラフ")
    mt = res.get("mccabe")
    if mt:
        lines.append(
            f"気液平衡曲線：y_eq = α_av x/[1+(α_av-1)x], α_av={mt['alpha_av']:.10g}"
        )
        lines.append("対角線：y=x")
        lines.append(f"精留部操作線：y={mt['m_rect']:.10g}x+({mt['b_rect']:.10g})")
        lines.append(f"回収部操作線：y={mt['m_strip']:.10g}x+({mt['b_strip']:.10g})")
        if mt["qline"]["vertical"]:
            lines.append(f"q線：x={mt['qline']['x']:.10g}（q≈1のため垂直線）")
        else:
            lines.append(f"q線：y={mt['qline']['m']:.10g}x+({mt['qline']['b']:.10g})")
        lines.append(
            f"作図範囲：0≤x≤1、0≤y≤1。平衡曲線401点、各操作線101点、"
            f"q線201点（垂直q線はx一定）、階段作図は計算した座標列を使用。"
        )
        lines.append(
            f"キー成分組成：x_D={mt['xD']:.10g}, x_B={mt['xB']:.10g}, "
            f"z_F={mt['zF']:.10g}; q線と精留部操作線の交点=({mt['xq']:.10g}, {mt['yq']:.10g})."
        )
    else:
        lines.append("McCabe–Thiele図は作成不可：" + res.get("mccabe_error", "理由不明"))

    lines.append("(d) 温度・圧力プロファイル（二軸グラフ）")
    lines.append("横軸のカテゴリ位置：留出液D=1、原料F=2、缶出液W=3")
    lines.append(
        f"左軸の温度点：[({1}, {res['TR']:.10g}), ({2}, {res['TF']:.10g}), ({3}, {res['TW']:.10g})] K"
    )
    lines.append(
        f"右軸の圧力点：[({1}, {res['PR']:.10g}), ({2}, {res['PF']:.10g}), ({3}, {res['PW']:.10g})] kPa"
    )
    lines.append("この図は3流れの離散値を線で結んだもので、連続的な相関式を仮定していません。")
    return "\n".join(lines)


# Excel export helpers -------------------------------------------------------
EXCEL_SHEET_NAMES = (
    "設計結果", "流れ・組成", "Antoine・平衡", "Flash計算",
    "Fenske計算", "Underwood計算", "段数相関", "McCabe-Thiele",
    "計算過程", "変数・単位", "グラフ式・描画条件",
)


def _excel_tables(res, comps):
    """Create high-precision, presentation-neutral tables for Excel export."""
    d_flow = list(res.get("d_flow", []))
    w_flow = list(res.get("b_flow", []))
    if not d_flow:
        d_flow = list(res.get("_distillate_flow", []))
    if not w_flow:
        w_flow = list(res.get("_bottoms_flow", []))

    def table(title, headers, rows):
        return {"title": title, "headers": list(headers), "rows": [list(r) for r in rows]}

    overview_rows = [
        ("ケース名", res.get("case", ""), "", ""),
        ("原料温度 T_F", res["TF"], "K", ""),
        ("レシーバー温度 T_R", res["TR"], "K", ""),
        ("塔頂温度 T_1", res["T1"], "K", res.get("t1_mode", "")),
        ("塔底温度 T_W", res["TW"], "K", ""),
        ("レシーバー圧力 P_R", res["PR"], "kPa", ""),
        ("塔頂圧力 P_1", res["P1"], "kPa", ""),
        ("フラッシュ代表圧力 P_F", res["PF"], "kPa", ""),
        ("塔底圧力 P_W", res["PW"], "kPa", ""),
        ("原料全流量 F", res["F_tot"], "kmol/h", ""),
        ("留出全流量 D", res["D"], "kmol/h", ""),
        ("缶出全流量 W", res["B"], "kmol/h", ""),
        ("フラッシュ液化率 q", res["q"], "-", ""),
        ("Fenske最小ステップ数 S_m", res["Sm_2_4"], "-", ""),
        ("Fenske最小理論段数 N_m", res["Nm"], "段", ""),
        ("Underwood最小還流比 R_m", res["Rm"], "-", ""),
        ("運転還流比 R", res["R"], "-", ""),
        ("Gilliland X", res["X"], "-", ""),
        ("Gilliland Y", res["Y"], "-", ""),
        ("理論ステップ数 S", res["S"], "段", ""),
        ("理論段数 N", res["N"], "段", ""),
        ("実段数", res["N_actual"], "段", "切り上げ"),
        ("仕様判定", "OK" if res["spec_ok"] else "NG", "", ""),
        ("塔頂温度解法", res.get("t1_mode", ""), "", "dew=露点 / bubble=泡点"),
        ("成分分配モード", res.get("split_mode", ""), "", "manual=手動 / auto=Fenske整合"),
        ("F入力単位", res.get("input_units", {}).get("F", "kmol/h"), "", ""),
        ("D入力単位", res.get("input_units", {}).get("D", "kmol/h"), "", ""),
        ("W入力単位", res.get("input_units", {}).get("W", "kmol/h"), "", ""),
    ]
    if res.get("NF") is not None:
        overview_rows.extend([
            ("Molokanov理論供給段 N_F", res["NF"], "段", ""),
            ("Molokanov実供給段", res["NF_actual"], "段", "切り上げ"),
        ])
    if res.get("kirkbride"):
        overview_rows.extend([
            ("Kirkbride N_R/N_S", res["kirkbride"]["ratio"], "-", "経験相関"),
            ("Kirkbride精留部段数 N_R", res["kirkbride"]["N_rectifying"], "段", "理論値"),
            ("Kirkbride回収部段数 N_S", res["kirkbride"]["N_stripping"], "段", "理論値"),
        ])
    if res.get("mccabe"):
        overview_rows.append(("McCabe–Thiele作図段数", res["mccabe"]["stages"], "段", "キー2成分の擬二成分近似"))

    streams = [
        table("流れ状態", ["流れ", "温度 [K]", "圧力 [kPa]", "全流量 [kmol/h]", "相・備考"], [
            ("原料（フラッシュ前）", res["TF"], res["PF"], res["F_tot"], "気液混合物"),
            ("原料液（フラッシュ後）", res["TF"], res["PF"], res["F_liquid"], "液相"),
            ("原料蒸気（フラッシュ後）", res["TF"], res["PF"], res["F_vapor"], "気相"),
            ("留出液 D", res["TR"], res["PR"], res["D"], "飽和液"),
            ("缶出液 W", res["TW"], res["PW"], res["B"], "液相"),
        ]),
        table("成分別流量・モル分率", ["流れ", "成分No.", "成分", "成分流量 [kmol/h]", "モル分率 [-]"],
              [row for name, flows, fracs in (
                  ("原料F", [c.F for c in comps], res["zF"]),
                  ("原料液L", res["feed_liquid_flow"], res["xF"]),
                  ("原料蒸気V", res["feed_vapor_flow"], res["yF"]),
                  ("留出液D", d_flow, res["xD"]),
                  ("缶出液W", w_flow, res["xB"]),
              ) for c, flow, frac in zip(comps, flows, fracs)
                for row in [(name, c.no, c.name, flow, frac)]]),
    ]
    estimates = res.get("fenske_zero_estimates", [])
    streams.append(table("Fenske逆算によるゼロ・微小流量成分（診断値）",
                         ["成分No.", "成分", "ゼロ入力側", "入力値 [kmol/h]", "逆算流量 [kmol/h]", "推算D_i [kmol/h]", "推算W_i [kmol/h]"],
                         [(e["no"], e["name"], e["zero_side"], e["input_zero_flow"], e["estimated_flow"], e["estimated_d"], e["estimated_w"]) for e in estimates]
                         or [(None, "対象成分なし", "", None, None, None, None)]))

    antoine_rows = []
    for i, c in enumerate(comps):
        t_range = ANTOINE_T_RANGES.get(c.no, (None, None))
        antoine_rows.append((c.no, c.name, c.A, c.B, c.C, t_range[0], t_range[1],
                             res["p_receiver"][i], res["p_feed"][i], res["p_top"][i],
                             res["p_bottom"][i], res["K"][i], res["alpha_feed"][i]))

    flash_tables = [
        table("フラッシュ条件", ["項目", "値", "単位"], [
            ("P_F", res["PF"], "kPa"), ("T_F", res["TF"], "K"),
            ("q", res["q"], "-"), ("f(0)", res["q_func"](0.0), "-"),
            ("f(q)", res["q_func"](res["q"]), "-"), ("f(1)", res["q_func"](1.0), "-"),
            ("F_L=qF", res["F_liquid"], "kmol/h"), ("F_V=(1-q)F", res["F_vapor"], "kmol/h"),
        ]),
        table("各成分のフラッシュ状態", ["No.", "成分", "z_Fi [-]", "p_Fi [kPa]", "P_F [kPa]", "K_Fi [-]", "x_Fi [-]", "y_Fi [-]", "液流量 [kmol/h]", "蒸気流量 [kmol/h]"],
              [(c.no, c.name, res["zF"][i], res["p_Fi"][i], res["PF"], res["K"][i], res["xF"][i], res["yF"][i], res["feed_liquid_flow"][i], res["feed_vapor_flow"][i]) for i, c in enumerate(comps)]),
        table("フラッシュ関数 f(q) のサンプル", ["q [-]", "f(q) [-]"],
              [(j / 100.0, res["q_func"](j / 100.0)) for j in range(101)]),
        table("フラッシュ診断グラフの関数式・描画条件", ["項目", "式・条件"], [
            ("描画関数", "f(q) = Σᵢ z_Fi/[q+(1-q)K_Fi] - 1"),
            ("横軸・範囲", "q [-]：0 ≤ q ≤ 1"),
            ("サンプリング", "1001点：q=j/1000, j=0,...,1000"),
            ("基準・補助線", "f(q)=0 の水平線、採用解 q の垂直線"),
        ]),
    ]

    pairs = fenske_all_pairs(comps, d_flow, w_flow, res["T1"], res["TW"])
    fenske_tables = [
        table("Fenske計算条件", ["項目", "値", "単位"], [
            ("キー成分ペア", f"{LIGHT_KEY_NO}-{HEAVY_KEY_NO}", ""),
            ("T_1", res["T1"], "K"), ("T_W", res["TW"], "K"),
            ("S_m", res["Sm_2_4"], "-"), ("N_m", res["Nm"], "段"),
        ]),
        table("全成分ペアのFenskeステップ数", ["成分ペア", "S_m = N_m + 1 [-]"],
              [(pair, value if math.isfinite(value) else None) for pair, value in pairs]),
        table("Fenske逆算によるゼロ・微小流量成分", ["成分No.", "成分", "ゼロ入力側", "入力値 [kmol/h]", "逆算流量 [kmol/h]", "推算D_i [kmol/h]", "推算W_i [kmol/h]", "αav(i/HK) [-]"],
              [(e["no"], e["name"], e["zero_side"], e["input_zero_flow"], e["estimated_flow"], e["estimated_d"], e["estimated_w"], e["alpha_av_i_hk"]) for e in estimates]
              or [(None, "対象成分なし", "", None, None, None, None, None)]),
    ]

    underwood_alpha_rows = [(c.no, c.name, res["alphas"][i], res["zF"][i], res["xD"][i]) for i, c in enumerate(comps)]
    root_rows = [(i, k, rm) for i, (k, rm) in enumerate(zip(res["roots"], res["Rm_roots"]), 1)]
    g_rows = []
    poles = sorted(set(float(a) for a in res["alphas"]))
    for left, right in zip(poles[:-1], poles[1:]):
        width = right - left
        if width <= 1e-8:
            continue
        for j in range(1, 41):
            k = left + width * j / 41.0
            try:
                g_val = res["g_func"](k)
                if math.isfinite(g_val) and abs(g_val) < 1e8:
                    g_rows.append((k, g_val))
            except (ValueError, ZeroDivisionError, OverflowError):
                continue
    alpha_pad = max(0.5, (max(res["alphas"]) - min(res["alphas"])) * 0.06)
    g_k_min = min(res["alphas"]) - alpha_pad
    g_k_max = max(res["alphas"]) + alpha_pad
    underwood_tables = [
        table("相対揮発度・組成", ["No.", "成分", "α_F1i [-]", "z_Fi [-]", "x_Di [-]"], underwood_alpha_rows),
        table("Underwood根と各最小還流比", ["根No.", "k [-]", "Rm(k) [-]"], root_rows),
        table("g(k)グラフの関数式・描画条件", ["項目", "式・条件"], [
            ("実際の描画関数", "g_plot(k) = k Σᵢ[z_Fi/(k-α_F1i)] - (1-q)"),
            ("根を求める等価式", "Σᵢ[z_Fi/(k-α_F1i)] - (1-q)/k = 0（k≠0）"),
            ("横軸・範囲", f"k [-]：{g_k_min:.12g} ≤ k ≤ {g_k_max:.12g}"),
            ("サンプリング", "1601点。等間隔で評価"),
            ("不連続点・外れ値処理", "|k-α_F1i|<0.025、非有限値、|g_plot(k)|≥30 は描画しない"),
            ("補助線", "g_plot(k)=0、採用根 k、極 k=α_F1i"),
            ("padの定義", f"max(0.5, 0.06×(αmax-αmin)) = {alpha_pad:.12g}"),
        ]),
        table("g(k)サンプル（極の間のみ）", ["k [-]", "g(k) [-]"], g_rows),
        table("採用値", ["項目", "値", "単位"], [
            ("q", res["q"], "-"), ("Rm", res["Rm"], "-"),
            ("還流倍率", res["R_mult"], "-"), ("R", res["R"], "-"),
        ]),
    ]

    stage_rows = [
        ("X", res["X"], "-"), ("Y", res["Y"], "-"), ("S_m", res["Sm_2_4"], "-"),
        ("S", res["S"], "段"), ("N", res["N"], "段"), ("η", res["eta"], "-"),
        ("実段数", res["N_actual"], "段"),
        ("N_mF", res.get("NmF"), "段"), ("N_F", res.get("NF"), "段"),
        ("実原料供給段", res.get("NF_actual"), "段"),
    ]
    if res.get("kirkbride"):
        kr = res["kirkbride"]
        stage_rows.extend([
            ("Kirkbride括弧内", kr["bracket"], "-"), ("N_R/N_S", kr["ratio"], "-"),
            ("N_R", kr["N_rectifying"], "段"), ("N_S", kr["N_stripping"], "段"),
            ("塔頂からの供給段概算", kr["feed_stage_from_top"], "段"),
        ])
    else:
        stage_rows.append(("Kirkbride適用不可理由", res.get("kirkbride_error", ""), ""))

    mt_tables = []
    mt = res.get("mccabe")
    if mt:
        mt_params = [
            ("xD", mt["xD"], "-"), ("xB", mt["xB"], "-"), ("zF", mt["zF"], "-"),
            ("αtop", mt["alpha_top"], "-"), ("αbottom", mt["alpha_bottom"], "-"),
            ("αav", mt["alpha_av"], "-"), ("m_rect", mt["m_rect"], "-"),
            ("b_rect", mt["b_rect"], "-"), ("m_strip", mt["m_strip"], "-"),
            ("b_strip", mt["b_strip"], "-"), ("xq", mt["xq"], "-"),
            ("yq", mt["yq"], "-"), ("階段段数", mt["stages"], "段"),
        ]
        mt_tables.append(table("McCabe–Thieleパラメータ", ["項目", "値", "単位"], mt_params))
        ql = mt["qline"]
        qline_formula = (f"x={ql['x']:.12g}（垂直線）" if ql["vertical"]
                         else f"y={ql['m']:.12g}x+({ql['b']:.12g})")
        mt_tables.append(table("McCabe–Thieleグラフの関数式・描画条件", ["項目", "式・条件"], [
            ("気液平衡曲線", f"y_eq = α_av x/[1+(α_av-1)x], α_av={mt['alpha_av']:.12g}"),
            ("対角線", "y=x"),
            ("精留部操作線", f"y={mt['m_rect']:.12g}x+({mt['b_rect']:.12g})"),
            ("回収部操作線", f"y={mt['m_strip']:.12g}x+({mt['b_strip']:.12g})"),
            ("q線", qline_formula),
            ("作図範囲", "0≤x≤1、0≤y≤1"),
            ("サンプリング", "平衡曲線401点、各操作線101点、q線201点。階段作図は計算座標列"),
            ("近似条件", "プロパン／n-ブタンの擬二成分近似。αは塔頂・塔底値の幾何平均で一定とする"),
        ]))
        alpha = mt["alpha_av"]
        eq_rows = []
        rect_rows = []
        strip_rows = []
        qline_rows = []
        for j in range(101):
            x = j / 100.0
            y_eq = alpha * x / (1.0 + (alpha - 1.0) * x)
            eq_rows.append((x, y_eq))
            if x <= mt["xq"]:
                rect_rows.append((x, mt["m_rect"] * x + mt["b_rect"]))
            if x >= mt["xB"] and x <= mt["xq"]:
                strip_rows.append((x, mt["m_strip"] * x + mt["b_strip"]))
            ql = mt["qline"]
            if ql["vertical"]:
                qline_rows.append((ql["x"], x))
            else:
                qline_rows.append((x, ql["m"] * x + ql["b"]))
        mt_tables.extend([
            table("気液平衡曲線 x-y", ["x [-]", "y_eq [-]"], eq_rows),
            table("精留部操作線", ["x [-]", "y [-]"], rect_rows),
            table("回収部操作線", ["x [-]", "y [-]"], strip_rows),
            table("q線（x-y座標。q=1はx一定）", ["x [-]", "y [-]"], qline_rows),
            table("階段作図座標", ["点No.", "x [-]", "y [-]"], [(i, x, y) for i, (x, y) in enumerate(zip(mt["step_x"], mt["step_y"]))]),
        ])
    else:
        mt_tables.append(table("McCabe–Thiele", ["状態", "理由"], [("作図不可", res.get("mccabe_error", ""))]))

    variable_rows = [
        ("F_i, D_i, W_i", "各成分の原料・留出・缶出流量", "kmol/h"),
        ("F, D, W", "各ストリームの全流量", "kmol/h"),
        ("z_Fi, x_Di, x_Wi", "原料・留出・缶出モル分率", "-"),
        ("T_F, T_R, T_1, T_W", "原料・レシーバー・塔頂・塔底温度", "K"),
        ("P_R, P_1, P_F, P_W", "レシーバー・塔頂・原料代表・塔底圧力", "kPa"),
        ("p_Fi", "原料温度における成分iの飽和蒸気圧", "kPa"),
        ("K_Fi", "フラッシュ平衡定数 p_Fi/P_F", "-"),
        ("q", "原料液化率", "-"), ("f(q)", "フラッシュ関数", "-"),
        ("α_F1i", "原料温度での基準成分1に対する相対揮発度", "-"),
        ("k", "Underwood方程式の根", "-"), ("R_m, R", "最小還流比・運転還流比", "-"),
        ("S_m, N_m", "最小ステップ数・最小理論段数", "-"),
        ("X, Y, S, N", "Gilliland/Molokanov相関の変数と段数", "- / 段"),
        ("N_R, N_S", "Kirkbride精留部・回収部理論段数", "段"),
        ("x, y", "McCabe–Thieleキー成分の液相・気相モル分率", "-"),
    ]

    graph_formula_tables = [
        table("フラッシュ診断グラフ f(q)", ["項目", "式・条件"], [
            ("関数", "f(q) = Σᵢ z_Fi/[q+(1-q)K_Fi] - 1"),
            ("描画範囲・点数", "0≤q≤1、1001点"),
            ("補助線", "f(q)=0、採用解q"),
        ]),
        table("Underwood診断グラフ g(k)", ["項目", "式・条件"], [
            ("実際の描画関数", "g_plot(k) = k Σᵢ[z_Fi/(k-α_F1i)] - (1-q)"),
            ("根を求める等価式", "Σᵢ[z_Fi/(k-α_F1i)] - (1-q)/k = 0（k≠0）"),
            ("描画範囲", f"{g_k_min:.12g}≤k≤{g_k_max:.12g}"),
            ("点数・除外条件", "1601点。|k-α_F1i|<0.025、非有限値、|g_plot(k)|≥30 は非表示"),
            ("補助線", "g_plot(k)=0、採用根、各極 α_F1i"),
        ]),
        table("McCabe–Thiele図", ["項目", "式・条件"], (
            [
                ("気液平衡曲線", f"y_eq=α_av x/[1+(α_av-1)x], α_av={res['mccabe']['alpha_av']:.12g}"),
                ("対角線", "y=x"),
                ("精留部操作線", f"y={res['mccabe']['m_rect']:.12g}x+({res['mccabe']['b_rect']:.12g})"),
                ("回収部操作線", f"y={res['mccabe']['m_strip']:.12g}x+({res['mccabe']['b_strip']:.12g})"),
                ("q線", (f"x={res['mccabe']['qline']['x']:.12g}" if res['mccabe']['qline']['vertical'] else
                          f"y={res['mccabe']['qline']['m']:.12g}x+({res['mccabe']['qline']['b']:.12g})")),
                ("範囲・点数", "0≤x,y≤1。平衡曲線401点、操作線101点、q線201点。階段作図座標は全点を使用"),
            ] if res.get("mccabe") else [("状態", "作図不可：" + res.get("mccabe_error", "理由不明"))]
        )),
        table("温度・圧力プロファイル", ["流れ", "横軸位置", "温度 [K]（左軸）", "圧力 [kPa]（右軸）"], [
            ("留出液D", 1, res["TR"], res["PR"]),
            ("原料F", 2, res["TF"], res["PF"]),
            ("缶出液W", 3, res["TW"], res["PW"]),
        ]),
    ]

    report = format_calculation_report(res, comps)
    return [
        ("設計結果", [table("設計条件・主要結果", ["項目", "値", "単位", "備考"], overview_rows)]),
        ("流れ・組成", streams),
        ("Antoine・平衡", [table("Antoine係数・蒸気圧・平衡定数", ["No.", "成分", "A", "B", "C", "適用下限 [K]", "適用上限 [K]", "p(TR) [kPa]", "p(TF) [kPa]", "p(T1) [kPa]", "p(TW) [kPa]", "K_Fi [-]", "α_F1i [-]"], antoine_rows)]),
        ("Flash計算", flash_tables),
        ("Fenske計算", fenske_tables),
        ("Underwood計算", underwood_tables),
        ("段数相関", [table("Gilliland・Molokanov・Kirkbride", ["項目", "値", "単位"], stage_rows)]),
        ("McCabe-Thiele", mt_tables),
        ("計算過程", [table("計算過程・式と数値代入", ["No.", "計算過程"], [(i, line) for i, line in enumerate(report.splitlines(), 1)])]),
        ("変数・単位", [table("主な変数と単位", ["記号", "定義・用途", "単位"], variable_rows)]),
        ("グラフ式・描画条件", graph_formula_tables),
    ]


def _require_openpyxl():
    try:
        import openpyxl  # noqa: F401
        return openpyxl
    except ImportError as exc:
        raise RuntimeError(
            "Excel出力にはopenpyxlが必要です。次のコマンドでインストールしてください:\n"
            "python -m pip install openpyxl"
        ) from exc


def export_new_excel(res, comps, output_path, display_digits=4):
    """Create a formatted multi-sheet XLSX with full-precision numeric values."""
    openpyxl = _require_openpyxl()
    from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    default = wb.active
    wb.remove(default)
    navy = "17365D"
    blue = "D9EAF7"
    light = "F3F6FA"
    thin = Side(style="thin", color="D5DCE5")
    digits = max(0, min(12, int(display_digits)))
    number_format = "0" if digits == 0 else "0." + "0" * digits
    scientific_format = "0.00E+00"

    for sheet_name, tables in _excel_tables(res, comps):
        ws = wb.create_sheet(sheet_name)
        ws.sheet_view.showGridLines = False
        max_cols = max((len(t["headers"]) for t in tables), default=4)
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_cols)
        title = ws.cell(1, 1, f"DISTILLATION DESIGNER | {sheet_name} | {res.get('case', '')}")
        title.font = Font(name="Yu Gothic", size=15, bold=True, color="FFFFFF")
        title.fill = PatternFill("solid", fgColor=navy)
        title.alignment = Alignment(vertical="center")
        ws.row_dimensions[1].height = 28
        row = 3
        table_no = 0
        for block in tables:
            table_no += 1
            width = max(1, len(block["headers"]))
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=width)
            h = ws.cell(row, 1, block["title"])
            h.font = Font(name="Yu Gothic", size=11, bold=True, color="FFFFFF")
            h.fill = PatternFill("solid", fgColor="4472C4")
            h.alignment = Alignment(vertical="center")
            row += 1
            for col, value in enumerate(block["headers"], 1):
                cell = ws.cell(row, col, value)
                cell.font = Font(name="Yu Gothic", bold=True, color="17365D")
                cell.fill = PatternFill("solid", fgColor=blue)
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cell.border = Border(bottom=thin)
            header_row = row
            row += 1
            for record in block["rows"]:
                for col, value in enumerate(record, 1):
                    cell = ws.cell(row, col, value)
                    cell.font = Font(name="Yu Gothic", size=10)
                    cell.alignment = Alignment(vertical="top", wrap_text=True)
                    cell.border = Border(bottom=Side(style="hair", color="E5EAF0"))
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        cell.number_format = scientific_format if value != 0 and abs(value) < 1e-6 else number_format
                if (row - header_row) % 2 == 0:
                    for col in range(1, width + 1):
                        ws.cell(row, col).fill = PatternFill("solid", fgColor=light)
                row += 1
            if block["rows"] and width >= 2:
                ref = f"A{header_row}:{get_column_letter(width)}{row - 1}"
                # Add filters only to data tables with unique, non-empty headers.
                if len(set(str(x) for x in block["headers"])) == len(block["headers"]):
                    ws.auto_filter.ref = ref
            row += 2
        ws.freeze_panes = "A4"
        for col in range(1, ws.max_column + 1):
            values = [len(str(ws.cell(r, col).value or "")) for r in range(1, ws.max_row + 1)]
            width = max(10, min(38, max(values, default=10) + 2))
            ws.column_dimensions[get_column_letter(col)].width = width
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.outlinePr.summaryBelow = True

    wb.properties.title = "DISTILLATION DESIGNER 設計計算結果"
    wb.properties.subject = "多成分蒸留塔 設計計算・可視化"
    wb.properties.creator = "DISTILLATION DESIGNER"
    wb.save(output_path)
    return Path(output_path)


def _template_report_rows(res, comps):
    """Flatten all export sheets into a single vertically stacked template report."""
    output = []
    for sheet_name, tables in _excel_tables(res, comps):
        output.append((f"【{sheet_name}】",))
        for block in tables:
            output.append((block["title"],))
            output.append(tuple(block["headers"]))
            output.extend(tuple(row) for row in block["rows"])
            output.append(())
        output.append(())
    return output


def export_to_excel_template(template_path, output_path, sheet_name, start_cell, res, comps,
                             display_digits=4, confirm_overwrite=None):
    """Write a structured report block into a selected sheet of an existing template.

    The source template is never modified; output_path must be a different file.
    Existing cells outside the report block and all original formatting remain intact.
    """
    openpyxl = _require_openpyxl()
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils.cell import coordinate_from_string, column_index_from_string, get_column_letter
    from pathlib import Path as _Path

    template_path = _Path(template_path).expanduser().resolve()
    output_path = _Path(output_path).expanduser().resolve()
    if template_path == output_path:
        raise ValueError("テンプレート原本を上書きしないでください。別名の保存先を指定してください。")
    keep_vba = template_path.suffix.lower() == ".xlsm"
    wb = openpyxl.load_workbook(template_path, keep_vba=keep_vba)
    if sheet_name not in wb.sheetnames:
        raise ValueError(f"指定シートが見つかりません: {sheet_name}")
    ws = wb[sheet_name]
    col_letters, start_row = coordinate_from_string(start_cell.upper())
    start_col = column_index_from_string(col_letters)
    rows = _template_report_rows(res, comps)
    max_width = max((len(r) for r in rows), default=1)
    max_row = start_row + len(rows) - 1
    max_col = start_col + max_width - 1

    # Writing into any merged range can cause a read-only cell error or disturb
    # the template layout, so fail clearly instead of partially modifying it.
    for merged in ws.merged_cells.ranges:
        if not (merged.max_row < start_row or merged.min_row > max_row
                or merged.max_col < start_col or merged.min_col > max_col):
            raise ValueError(
                f"書き込み範囲が結合セル {merged} と重なっています。"
                "結合セルと重ならない開始セルを指定してください。"
            )

    occupied = []
    for row in ws.iter_rows(min_row=start_row, max_row=max_row,
                            min_col=start_col, max_col=max_col):
        for cell in row:
            if cell.value not in (None, ""):
                occupied.append(cell.coordinate)
                if len(occupied) >= 5:
                    break
        if len(occupied) >= 5:
            break
    if occupied and confirm_overwrite and not confirm_overwrite(occupied, max_row, max_col):
        return None

    section_fill = PatternFill("solid", fgColor="17365D")
    table_fill = PatternFill("solid", fgColor="D9EAF7")
    digits = max(0, min(12, int(display_digits)))
    number_format = "0" if digits == 0 else "0." + "0" * digits
    for r_offset, record in enumerate(rows):
        excel_row = start_row + r_offset
        for c_offset, value in enumerate(record):
            cell = ws.cell(excel_row, start_col + c_offset)
            # Preserve the template's original border before changing any value
            # or adding fallback formatting. This is deliberately explicit:
            # writing a report must never erase the user's pre-drawn cell frames.
            original_border = copy_style(cell.border)
            cell.value = value
            # Keep existing template styles. Only add unobtrusive formatting to empty/default cells.
            if value is not None and cell.style_id == 0:
                if len(record) == 1 and isinstance(value, str) and value.startswith("【"):
                    cell.font = Font(bold=True, color="FFFFFF")
                    cell.fill = section_fill
                elif len(record) == 1:
                    cell.font = Font(bold=True, color="1F1F1F")
                elif r_offset > 0 and len(record) > 1 and all(isinstance(v, str) for v in record):
                    cell.fill = table_fill
                    cell.font = Font(bold=True, color="17365D")
                cell.alignment = Alignment(vertical="top", wrap_text=True)
            if (isinstance(value, (float, int)) and not isinstance(value, bool)
                    and cell.number_format == "General"):
                cell.number_format = ("0.00E+00" if value != 0 and abs(value) < 1e-6
                                     else number_format)
            # Restore the exact original border object after all style operations.
            cell.border = original_border
    # Width changes are intentionally not made in template mode to preserve its layout.
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path


class DistillationGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("DISTILLATION DESIGNER")
        self.geometry("1180x900")
        self.minsize(960, 720)
        self.out_dir = Path(__file__).resolve().parent
        # Never use PyInstaller's _MEIPASS extraction directory for user output.
        self.graph_save_dir = Path.home() / "Documents" / "DISTILLATION DESIGNER"
        self.last_result = None
        self.last_comps = None
        # Exact internally calculated D/W flows paired with their rounded UI text.
        self._auto_split_cache = {}
        self._build_ui()

    def _build_ui(self):
        pad = {"padx": 6, "pady": 4}

        # Put operating conditions on their own notebook page so the entire
        # window can be devoted to one logical view at a time.
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=8)
        self.conditions_tab = ttk.Frame(self.notebook)
        self.summary_tab = ttk.Frame(self.notebook)
        self.process_tab = ttk.Frame(self.notebook)
        self.stream_tab = ttk.Frame(self.notebook)
        self.mccabe_tab = ttk.Frame(self.notebook)
        self.profile_tab = ttk.Frame(self.notebook)
        self.diagnostic_tab = ttk.Frame(self.notebook)
        self.variables_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.conditions_tab, text="運転条件")
        self.notebook.add(self.summary_tab, text="設計結果")
        self.notebook.add(self.process_tab, text="計算過程（式・数値）")
        self.notebook.add(self.stream_tab, text="流れ・組成")
        self.notebook.add(self.mccabe_tab, text="McCabe–Thiele図")
        self.notebook.add(self.profile_tab, text="温度・圧力（第二軸）")
        self.notebook.add(self.diagnostic_tab, text="計算診断グラフ")
        self.notebook.add(self.variables_tab, text="変数・単位一覧")

        cond = ttk.LabelFrame(self.conditions_tab, text="運転条件（空白は既定値）")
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

        opt = ttk.LabelFrame(self.conditions_tab, text="計算・表示オプション")
        opt.pack(fill="x", padx=10, pady=6)
        self.t1_mode_var = tk.StringVar(value="露点型")
        self.split_mode_var = tk.StringVar(value="手動（入力値）")
        self.legend_outside_var = tk.BooleanVar(value=True)
        self.display_digits_var = tk.IntVar(value=4)
        ttk.Label(opt, text="塔頂温度T1の解法").grid(row=0, column=0, sticky="w", **pad)
        ttk.Combobox(opt, textvariable=self.t1_mode_var, state="readonly",
                     values=["露点型", "泡点型"], width=16).grid(
            row=1, column=0, sticky="ew", **pad)
        ttk.Label(opt, text="成分分配の調整").grid(row=0, column=1, sticky="w", **pad)
        ttk.Combobox(opt, textvariable=self.split_mode_var, state="readonly",
                     values=["手動（入力値）", "自動（Fenske整合）"], width=20).grid(
            row=1, column=1, sticky="ew", **pad)
        ttk.Checkbutton(opt, text="凡例をプロット領域の外に表示",
                        variable=self.legend_outside_var).grid(
            row=1, column=2, sticky="w", **pad)
        ttk.Label(opt, text="流量・モル分率の表示小数桁数").grid(
            row=0, column=3, sticky="w", **pad)
        digits_spin = ttk.Spinbox(
            opt, from_=0, to=12, increment=1, width=6,
            textvariable=self.display_digits_var, command=self._on_display_digits_changed
        )
        digits_spin.grid(row=1, column=3, sticky="w", **pad)
        digits_spin.bind("<FocusOut>", self._on_display_digits_changed)
        digits_spin.bind("<Return>", self._on_display_digits_changed)
        self.display_digits_var.trace_add("write", self._on_display_digits_changed)
        for col in range(4):
            opt.columnconfigure(col, weight=1)

        tbl = ttk.LabelFrame(self.conditions_tab, text="成分流量入力（内部計算単位はkmol/h）")
        tbl.pack(fill="x", padx=10, pady=6)
        self.flow_units = {key: tk.StringVar(value="kmol/h") for key in ("F", "D", "W")}
        self._last_flow_units = {key: "kmol/h" for key in ("F", "D", "W")}
        self.total_vars = {
            "F": tk.StringVar(value=f"{sum(c.F for c in BASE_COMPS):.6f}"),
            "D": tk.StringVar(value="205.900000"),
            "W": tk.StringVar(value="109.700000"),
        }
        self.total_entries = {}
        self.f_vars, self.d_vars, self.b_vars = [], [], []
        self.flow_header_labels = {}

        unit_frame = ttk.Frame(tbl)
        unit_frame.grid(row=0, column=0, columnspan=5, sticky="ew", padx=4, pady=4)
        stream_specs = (("F", "原料 F"), ("D", "留出液 D"), ("W", "缶出液 W"))
        for col, (key, label) in enumerate(stream_specs):
            block = ttk.LabelFrame(unit_frame, text=label)
            block.grid(row=0, column=col, sticky="ew", padx=4, pady=2)
            ttk.Label(block, text="各成分の入力単位").grid(row=0, column=0, sticky="w", padx=4, pady=2)
            combo = ttk.Combobox(block, textvariable=self.flow_units[key],
                                 state="readonly", values=FLOW_UNITS, width=13)
            combo.grid(row=1, column=0, sticky="ew", padx=4, pady=2)
            combo.bind("<<ComboboxSelected>>",
                       lambda event, stream=key: self._on_flow_unit_changed(stream))
            ttk.Label(block, text="全流量[kmol/h]（モル分率入力時）").grid(
                row=2, column=0, sticky="w", padx=4, pady=(4, 0)
            )
            total_entry = ttk.Entry(block, textvariable=self.total_vars[key], width=16)
            total_entry.grid(row=3, column=0, sticky="ew", padx=4, pady=2)
            self.total_entries[key] = total_entry
            block.columnconfigure(0, weight=1)
            unit_frame.columnconfigure(col, weight=1)

        ttk.Label(tbl, text="No", font=("TkDefaultFont", 9, "bold")).grid(row=1, column=0, **pad)
        ttk.Label(tbl, text="成分", font=("TkDefaultFont", 9, "bold")).grid(row=1, column=1, **pad)
        for col, key in enumerate(("F", "D", "W"), start=2):
            label = ttk.Label(tbl, text=f"{format_display_notation(key + '_i')} [{self.flow_units[key].get()}]",
                              font=("TkDefaultFont", 9, "bold"))
            label.grid(row=1, column=col, **pad)
            self.flow_header_labels[key] = label

        for i, comp in enumerate(BASE_COMPS):
            row = i + 2
            ttk.Label(tbl, text=str(comp.no)).grid(row=row, column=0, **pad)
            ttk.Label(tbl, text=display_component_name(comp.name)).grid(row=row, column=1, **pad)
            fv = tk.StringVar(value=str(comp.F))
            dv = tk.StringVar(value="")
            wv = tk.StringVar(value="")
            ttk.Entry(tbl, textvariable=fv, width=14).grid(row=row, column=2, **pad)
            ttk.Entry(tbl, textvariable=dv, width=14).grid(row=row, column=3, **pad)
            ttk.Entry(tbl, textvariable=wv, width=14).grid(row=row, column=4, **pad)
            self.f_vars.append(fv)
            self.d_vars.append(dv)
            self.b_vars.append(wv)
        self._update_total_entry_states()

        buttons = ttk.Frame(self.conditions_tab)
        buttons.pack(fill="x", padx=10, pady=3)
        ttk.Button(buttons, text="計算実行", command=lambda: self.execute(save_graphs=False)).pack(side="left", padx=4)
        ttk.Button(buttons, text="計算＋グラフ保存", command=lambda: self.execute(save_graphs=True)).pack(side="left", padx=4)
        ttk.Button(buttons, text="留出/缶出をクリア", command=self.clear_db).pack(side="left", padx=4)
        ttk.Button(buttons, text="グラフ保存先を選択", command=self.select_graph_save_dir).pack(side="left", padx=4)
        self.graph_save_dir_label = ttk.Label(
            buttons, text=f"保存先: {self.graph_save_dir}", anchor="w"
        )
        self.graph_save_dir_label.pack(side="left", padx=8, fill="x", expand=True)

        excel_buttons = ttk.Frame(self.conditions_tab)
        excel_buttons.pack(fill="x", padx=10, pady=(2, 8))
        ttk.Button(excel_buttons, text="Excel出力（新規ブック）",
                   command=self.export_excel_new).pack(side="left", padx=4)
        ttk.Button(excel_buttons, text="Excel出力（既存テンプレート）",
                   command=self.export_excel_template).pack(side="left", padx=4)
        ttk.Label(excel_buttons, text="※計算実行後に使用できます。", foreground="#666666").pack(side="left", padx=8)

        self.summary_text = self._make_text(self.summary_tab)
        self.process_text = self._make_text(self.process_tab)
        self._build_stream_tables()
        self._build_variable_table()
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

    def _update_total_entry_states(self):
        for key, entry in self.total_entries.items():
            entry.configure(state=("normal" if self.flow_units[key].get() == "モル分率[-]" else "disabled"))

    def _on_flow_unit_changed(self, stream):
        """Preserve entered physical values when changing a stream's input unit."""
        old_unit = self._last_flow_units[stream]
        new_unit = self.flow_units[stream].get()
        if old_unit == new_unit:
            self._update_total_entry_states()
            return
        entries = {"F": self.f_vars, "D": self.d_vars, "W": self.b_vars}[stream]
        total = read_float_or_default(self.total_vars[stream].get(), 0.0, f"{stream}全流量")
        raw_values = [parse_opt_float(variable.get()) for variable in entries]
        cached = self._auto_split_cache.get(stream)
        if (cached and cached["unit"] == old_unit
                and [variable.get() for variable in entries] == cached["display"]):
            exact_flows = list(cached["flows"])
            if old_unit == "モル分率[-]":
                cached_total = float(cached.get("total_display") or 0.0)
                entered_total = read_float_or_default(
                    self.total_vars[stream].get(), 0.0, f"{stream}全流量"
                )
                if cached_total <= 0 or entered_total <= 0:
                    messagebox.showwarning("単位変更", "モル分率入力の全流量は正の値にしてください。")
                    self.flow_units[stream].set(old_unit)
                    self._update_total_entry_states()
                    return
                exact_flows = [value / cached_total * entered_total for value in exact_flows]
            exact_total = sum(exact_flows)
            if new_unit == "モル分率[-]":
                if exact_total <= 0:
                    messagebox.showwarning("単位変更", "全流量が0の列はモル分率へ変換できません。")
                    self.flow_units[stream].set(old_unit)
                    self._update_total_entry_states()
                    return
                self.total_vars[stream].set(f"{exact_total:.15g}")
            digits = self._get_display_digits()
            converted = [
                format_display_number(
                    kmol_h_to_flow(value, new_unit,
                                   exact_total if new_unit == "モル分率[-]" else None),
                    digits,
                )
                for value in exact_flows
            ]
            for variable, value in zip(entries, converted):
                variable.set(value)
            self._auto_split_cache[stream] = {
                "flows": exact_flows, "unit": new_unit, "display": list(converted),
                "total_display": (self.total_vars[stream].get()
                                  if new_unit == "モル分率[-]" else None),
            }
            self._last_flow_units[stream] = new_unit
            self.flow_header_labels[stream].configure(
                text=f"{format_display_notation(stream + '_i')} [{new_unit}]"
            )
            self._update_total_entry_states()
            return
        if new_unit == "モル分率[-]" and old_unit != "モル分率[-]":
            populated = [value is not None for value in raw_values]
            if any(populated) and not all(populated):
                messagebox.showwarning(
                    "単位変更",
                    f"{stream}列に一部だけ入力があります。モル分率へ変換する場合は、"
                    "全成分を入力するか、いったん列をすべて空欄にしてください。"
                )
                self.flow_units[stream].set(old_unit)
                self._update_total_entry_states()
                return
            if all(populated):
                total = sum(flow_to_kmol_h(value, old_unit) for value in raw_values)
                if total <= 0:
                    messagebox.showwarning("単位変更", "全流量が0の列はモル分率へ変換できません。")
                    self.flow_units[stream].set(old_unit)
                    self._update_total_entry_states()
                    return
                self.total_vars[stream].set(f"{total:.15g}")
        converted = []
        for raw in raw_values:
            if raw is None:
                converted.append(None)
                continue
            kmol_h = flow_to_kmol_h(raw, old_unit, total if old_unit == "モル分率[-]" else None)
            converted.append(kmol_h_to_flow(kmol_h, new_unit, total if new_unit == "モル分率[-]" else None))
        for variable, value in zip(entries, converted):
            variable.set("" if value is None else f"{value:.15g}")
        self._last_flow_units[stream] = new_unit
        self.flow_header_labels[stream].configure(
            text=f"{format_display_notation(stream + '_i')} [{new_unit}]"
        )
        self._update_total_entry_states()

    def _build_variable_table(self):
        frame = ttk.Frame(self.variables_tab)
        frame.pack(fill="both", expand=True, padx=8, pady=8)
        cols = ("symbol", "meaning", "definition", "unit")
        tree = ttk.Treeview(frame, columns=cols, show="headings")
        headers = {
            "symbol": "記号", "meaning": "名称",
            "definition": "定義・用途", "unit": "単位",
        }
        widths = {"symbol": 125, "meaning": 190, "definition": 520, "unit": 120}
        for col in cols:
            tree.heading(col, text=headers[col])
            tree.column(col, width=widths[col], anchor="w", stretch=(col == "definition"))
        rows = [
            ("F", "原料全流量", "原料中の全成分流量の合計", "kmol/h"),
            ("D", "留出液全流量", "留出液中の全成分流量の合計", "kmol/h"),
            ("W", "缶出液全流量", "缶出液中の全成分流量の合計", "kmol/h"),
            ("F_i", "原料成分流量", "成分iの原料流量。内部計算の基準単位", "kmol/h"),
            ("D_i", "留出成分流量", "成分iの留出流量", "kmol/h"),
            ("W_i", "缶出成分流量", "成分iの缶出流量", "kmol/h"),
            ("各成分入力", "F_i・D_i・W_iの入力値", "ストリーム別に単位選択。内部計算前にkmol/hへ換算", "kmol/h / mol/s / -"),
            ("F_total,D_total,W_total", "分率入力時の全流量", "モル分率[-]で入力する場合の基準全流量", "kmol/h"),
            ("z_Fi", "原料モル分率", "F_i/F", "-"),
            ("x_Di", "留出液モル分率", "D_i/D", "-"),
            ("x_Wi", "缶出液モル分率", "W_i/W", "-"),
            ("x_Fi", "フラッシュ後液相モル分率", "q=0のケースを除き z_Fi/[q+(1-q)K_i]", "-"),
            ("y_Fi", "フラッシュ後気相モル分率", "K_i x_Fi", "-"),
            ("T_F", "原料温度", "原料フラッシュ温度", "K"),
            ("T_R", "レシーバー温度", "留出液を飽和液とする温度", "K"),
            ("T_1", "塔頂温度", "選択した露点型または泡点型の平衡温度", "K"),
            ("T_W", "塔底温度", "缶出液の泡点温度", "K"),
            ("P_R", "レシーバー圧力", "Σ x_Di p_sat,i(T_R)", "kPa"),
            ("P_1", "塔頂圧力", "P_R + 留出配管圧力損失", "kPa"),
            ("P_F", "原料段代表圧力", "(P_1+P_W)/2", "kPa"),
            ("P_W", "塔底圧力", "P_1 + 全トレー圧力損失", "kPa"),
            ("ΔP_pipe", "留出配管圧力損失", "レシーバーから塔頂までの圧力損失", "kPa"),
            ("ΔP_tray", "全トレー圧力損失", "塔頂から塔底までの合計圧力損失", "kPa"),
            ("p_sat,i", "飽和蒸気圧", "Antoine式で算出する成分iの蒸気圧", "kPa"),
            ("p_Fi", "原料温度での成分蒸気圧", "p_Fi=p_sat,i(T_F)。フラッシュK_Fiの分子", "kPa"),
            ("A_i, B_i, C_i", "Antoine係数", "ln(p[Pa])=A_i-B_i/(C_i+T[K])", "A_i:[-], B_i,C_i:[K]"),
            ("K_i", "気液平衡定数", "p_sat,i/P_F（Raoult近似）", "-"),
            ("α_i", "相対揮発度", "キー成分または基準成分に対する揮発度比", "-"),
            ("q", "原料液化率", "原料中の液相流量/原料全流量", "-"),
            ("f(q)", "フラッシュ関数", "Σ z_Fi/[q+(1-q)K_Fi]-1。非自明根から液化率qを求める", "-"),
            ("k", "Underwood根", "Underwood方程式の解", "-"),
            ("R_m", "最小還流比", "Underwood法で求める最小還流比", "-"),
            ("R", "還流比", "R=(R/R_m)×R_m", "-"),
            ("R/R_m", "還流倍率", "運転還流比と最小還流比の比", "-"),
            ("S_m", "最小ステップ数", "Fenske式による最小段数+1", "-"),
            ("N_m", "最小理論段数", "N_m=S_m-1", "段"),
            ("X, Y", "Gilliland変数", "還流比と理論段数の相関に用いる無次元変数", "-"),
            ("S", "理論ステップ数", "Gilliland/Molokanov相関によるN+1", "段"),
            ("N", "理論段数", "S-1。実段数計算前の理論値", "段"),
            ("η", "塔効率", "実段数換算に使用する総合効率", "-"),
            ("N_actual", "実段数", "ceil(N/η)", "段"),
            ("N_mF", "最小原料供給段数", "塔頂から原料供給段までのFenske最小段数", "段"),
            ("N_F", "理論原料供給段", "Molokanov法による塔頂からの供給段推算", "段"),
            ("N_F,actual", "実原料供給段", "ceil(N_F/η)", "段"),
            ("N_R,N_S", "精留部・回収部段数", "Kirkbride式による理論段数配分", "段"),
            ("N_R/N_S", "Kirkbride段数比", "精留部段数と回収部段数の比", "-"),
        ]
        for row in rows:
            tree.insert("", "end", values=tuple(format_display_notation(value) for value in row))
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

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

        estimate_box = ttk.LabelFrame(outer, text="Fenske式から逆算したゼロ流量成分の推算値（診断用・実入力は変更しません）")
        estimate_box.pack(fill="x", expand=False, pady=(8, 0))
        estimate_cols = ("component", "zero_side", "input_value", "estimated", "estimated_d", "estimated_w")
        self.fenske_tree = ttk.Treeview(estimate_box, columns=estimate_cols, show="headings", height=4)
        estimate_headers = {
            "component": "成分", "zero_side": "ゼロ入力の側",
            "input_value": "入力値 [kmol/h]",
            "estimated": "Fenske逆算値 [kmol/h]",
            "estimated_d": "推算D_i [kmol/h]",
            "estimated_w": "推算W_i [kmol/h]",
        }
        for col in estimate_cols:
            self.fenske_tree.heading(col, text=estimate_headers[col])
            self.fenske_tree.column(col, width=190, anchor="center")
        self.fenske_tree.pack(fill="x", expand=True, padx=4, pady=4)

    def _replace_figure(self, parent, fig, old_canvas):
        """Embed a proportionally scaled Matplotlib figure in a vertical scroller.

        The old implementation changed both figure width and height to the
        entire tab viewport. That stretched wide figures and clipped tall ones.
        Here the original figure aspect ratio is preserved; tall figures scroll.
        """
        for child in parent.winfo_children():
            child.destroy()

        host = ttk.Frame(parent)
        host.pack(fill="both", expand=True)
        scroll_canvas = tk.Canvas(host, highlightthickness=0, borderwidth=0)
        v_scroll = ttk.Scrollbar(host, orient="vertical", command=scroll_canvas.yview)
        scroll_canvas.configure(yscrollcommand=v_scroll.set)
        v_scroll.pack(side="right", fill="y")
        scroll_canvas.pack(side="left", fill="both", expand=True)

        inner = ttk.Frame(scroll_canvas)
        window_id = scroll_canvas.create_window((0, 0), window=inner, anchor="nw")
        figure_canvas = FigureCanvasTkAgg(fig, master=inner)
        widget = figure_canvas.get_tk_widget()
        widget.pack(side="top", anchor="n", pady=8)

        original_w, original_h = fig.get_size_inches()
        aspect = original_w / max(original_h, 1e-9)
        resize_state = {"last_width": None}

        def update_scroll_region(_event=None):
            scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all"))

        def resize_figure(event):
            viewport_width = max(300, int(event.width))
            # Keep charts readable on large screens without growing endlessly.
            content_width = max(260, min(viewport_width - 16, 1400))
            if resize_state["last_width"] == content_width:
                scroll_canvas.itemconfigure(window_id, width=viewport_width)
                scroll_canvas.after_idle(update_scroll_region)
                return
            resize_state["last_width"] = content_width
            content_height = max(1, int(round(content_width / aspect)))
            dpi = fig.get_dpi()
            fig.set_size_inches(content_width / dpi, content_height / dpi, forward=False)
            widget.configure(width=content_width, height=content_height)
            scroll_canvas.itemconfigure(window_id, width=viewport_width)
            figure_canvas.draw_idle()
            scroll_canvas.after_idle(update_scroll_region)

        inner.bind("<Configure>", update_scroll_region, add="+")
        scroll_canvas.bind("<Configure>", resize_figure, add="+")

        def on_mousewheel(event):
            if getattr(event, "delta", 0):
                units = int(-event.delta / 120)
                if units == 0:
                    units = -1 if event.delta > 0 else 1
                scroll_canvas.yview_scroll(units, "units")
            elif getattr(event, "num", None) == 4:
                scroll_canvas.yview_scroll(-1, "units")
            elif getattr(event, "num", None) == 5:
                scroll_canvas.yview_scroll(1, "units")
            return "break"

        for target in (scroll_canvas, inner, widget):
            target.bind("<MouseWheel>", on_mousewheel, add="+")
            target.bind("<Button-4>", on_mousewheel, add="+")
            target.bind("<Button-5>", on_mousewheel, add="+")

        figure_canvas.draw()
        parent.after_idle(lambda: resize_figure(type("Event", (), {
            "width": max(parent.winfo_width(), 600), "height": parent.winfo_height()
        })()))
        return figure_canvas

    def select_graph_save_dir(self):
        """Choose a persistent output directory for exported PNG figures."""
        initial = self.graph_save_dir
        if not initial.exists():
            initial = Path.home()
        selected = filedialog.askdirectory(
            title="グラフの保存先フォルダを選択",
            initialdir=str(initial),
            mustexist=True,
        )
        if selected:
            self.graph_save_dir = Path(selected).expanduser().resolve()
            self.graph_save_dir_label.configure(text=f"保存先: {self.graph_save_dir}")

    def _get_display_digits(self):
        try:
            return max(0, min(12, int(self.display_digits_var.get())))
        except (ValueError, tk.TclError):
            return 4

    def _stream_entries(self, stream):
        return {"D": self.d_vars, "W": self.b_vars}[stream]

    def _cached_stream_flows(self, stream):
        """Return exact cached flows only while the rounded entry text is unchanged."""
        cache = self._auto_split_cache.get(stream)
        if not cache or cache["unit"] != self.flow_units[stream].get():
            return None
        current = [variable.get() for variable in self._stream_entries(stream)]
        if current != cache["display"]:
            return None
        flows = list(cache["flows"])
        if self.flow_units[stream].get() == "モル分率[-]":
            old_total = float(cache.get("total_display") or 0.0)
            new_total = read_float_or_default(
                self.total_vars[stream].get(), 0.0, f"{stream}全流量"
            )
            if old_total <= 0 or new_total <= 0:
                return None
            if not math.isclose(old_total, new_total, rel_tol=0.0, abs_tol=1e-12):
                # If only the total-flow input changed, preserve the exact
                # cached composition and scale the component flows to it.
                flows = [value / old_total * new_total for value in flows]
                cache["flows"] = list(flows)
                cache["total_display"] = f"{new_total:.15g}"
        return flows

    def _write_cached_stream_flows(self, stream, flows):
        """Write rounded values for display while retaining full-precision flows."""
        unit = self.flow_units[stream].get()
        total = sum(flows)
        total_display = None
        if unit == "モル分率[-]":
            if total <= 0:
                raise ValueError(f"{stream}列は全流量が0のためモル分率表示にできません。")
            total_display = f"{total:.15g}"
            self.total_vars[stream].set(total_display)
        digits = self._get_display_digits()
        display_values = []
        for flow in flows:
            shown = kmol_h_to_flow(flow, unit, total if unit == "モル分率[-]" else None)
            display_values.append(format_display_number(shown, digits))
        for variable, shown in zip(self._stream_entries(stream), display_values):
            variable.set(shown)
        self._auto_split_cache[stream] = {
            "flows": list(flows), "unit": unit, "display": list(display_values),
            "total_display": total_display,
        }

    def _on_display_digits_changed(self, *_args):
        """Refresh flow tables and rounded auto-split entries at the chosen precision."""
        if self.last_result is not None and self.last_comps is not None and hasattr(self, "state_tree"):
            try:
                self._fill_stream_tables(self.last_result, self.last_comps)
                for stream in ("D", "W"):
                    cached = self._cached_stream_flows(stream)
                    if cached is not None:
                        self._write_cached_stream_flows(stream, cached)
            except (ValueError, tk.TclError):
                pass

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

        digits = self._get_display_digits()
        for stream_name, temperature, pressure, total_flow, phase, mole_fracs, component_flows in streams:
            self.state_tree.insert("", "end", values=(
                stream_name, f"{temperature:.4f}", f"{pressure:.4f}",
                format_display_number(total_flow, digits), phase,
            ))
            for comp, flow, mole_fraction in zip(comps, component_flows, mole_fracs):
                self.comp_tree.insert("", "end", values=(
                    stream_name, display_component_name(comp.name),
                    format_display_number(flow, digits),
                    format_display_number(mole_fraction, digits),
                ))
        for item in self.fenske_tree.get_children():
            self.fenske_tree.delete(item)
        estimates = res.get("fenske_zero_estimates", [])
        if estimates:
            for estimate in estimates:
                self.fenske_tree.insert("", "end", values=(
                    f"No.{estimate['no']} {display_component_name(estimate['name'])}", estimate["zero_side"],
                    f"{estimate['input_zero_flow']:.8e}",
                    f"{estimate['estimated_flow']:.8e}",
                    f"{estimate['estimated_d']:.8e}",
                    f"{estimate['estimated_w']:.8e}",
                ))
        else:
            self.fenske_tree.insert("", "end", values=("対象成分なし", "—", "—", "—", "—", "—"))

    def _ensure_result_for_export(self):
        if self.last_result is None or self.last_comps is None:
            messagebox.showinfo("Excel出力", "先に運転条件タブで計算を実行してください。")
            return False
        return True

    def export_excel_new(self):
        """Export calculation results to a newly generated multi-sheet workbook."""
        if not self._ensure_result_for_export():
            return
        case_name = re.sub(r"[^0-9A-Za-zぁ-んァ-ヶ一-龠._-]+", "_", self.last_result.get("case", "design"))
        path = filedialog.asksaveasfilename(
            title="設計計算結果Excelの保存先",
            initialdir=str(self.graph_save_dir),
            initialfile=f"{case_name or 'design'}_設計計算結果.xlsx",
            defaultextension=".xlsx",
            filetypes=[("Excelブック", "*.xlsx")],
        )
        if not path:
            return
        if Path(path).exists() and not messagebox.askyesno(
                "上書き確認", f"次のファイルは既に存在します。上書きしますか？\n{path}"):
            return
        try:
            saved = export_new_excel(
                self.last_result, self.last_comps, path,
                display_digits=self._get_display_digits(),
            )
            messagebox.showinfo("Excel出力完了", f"11シートの計算データを保存しました。\n{saved}")
        except Exception as exc:
            messagebox.showerror("Excel出力エラー", str(exc))

    def _choose_template_target(self, sheet_names):
        """Small modal dialog to select a worksheet and upper-left output cell."""
        dialog = tk.Toplevel(self)
        dialog.title("テンプレート出力先")
        dialog.transient(self)
        dialog.grab_set()
        dialog.resizable(False, False)
        result = {"value": None}
        frame = ttk.Frame(dialog, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="書き込み先のワークシート").grid(row=0, column=0, sticky="w", pady=4)
        sheet_var = tk.StringVar(value=sheet_names[0] if sheet_names else "")
        combo = ttk.Combobox(frame, textvariable=sheet_var, values=sheet_names,
                             state="readonly", width=32)
        combo.grid(row=1, column=0, sticky="ew", pady=4)
        ttk.Label(frame, text="書き込み開始セル（例：A1、C5）").grid(row=2, column=0, sticky="w", pady=(8, 4))
        cell_var = tk.StringVar(value="A1")
        ttk.Entry(frame, textvariable=cell_var, width=16).grid(row=3, column=0, sticky="w", pady=4)
        ttk.Label(frame, text="選択セルから下方向へ、全計算表を順番に書き込みます。\nテンプレート原本は変更せず、別ファイルとして保存します。",
                  foreground="#555555", justify="left").grid(row=4, column=0, sticky="w", pady=(8, 4))
        buttons = ttk.Frame(frame)
        buttons.grid(row=5, column=0, sticky="e", pady=(10, 0))

        def accept():
            cell = cell_var.get().strip().upper()
            if not re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]*", cell):
                messagebox.showerror("入力エラー", "開始セルはA1やC5の形式で指定してください。", parent=dialog)
                return
            result["value"] = (sheet_var.get(), cell)
            dialog.destroy()

        ttk.Button(buttons, text="キャンセル", command=dialog.destroy).pack(side="right", padx=4)
        ttk.Button(buttons, text="次へ", command=accept).pack(side="right", padx=4)
        dialog.bind("<Return>", lambda _e: accept())
        self.wait_window(dialog)
        return result["value"]

    def export_excel_template(self):
        """Export calculation results into a selected area of an existing workbook."""
        if not self._ensure_result_for_export():
            return
        template_path = filedialog.askopenfilename(
            title="Excelテンプレートを選択",
            filetypes=[("Excelブック", "*.xlsx *.xlsm"), ("Excelブック（xlsx）", "*.xlsx"),
                       ("マクロ有効ブック（xlsm）", "*.xlsm")],
        )
        if not template_path:
            return
        try:
            openpyxl = _require_openpyxl()
            keep_vba = Path(template_path).suffix.lower() == ".xlsm"
            template_wb = openpyxl.load_workbook(template_path, read_only=True, keep_vba=keep_vba)
            sheet_names = list(template_wb.sheetnames)
            template_wb.close()
            target = self._choose_template_target(sheet_names)
            if not target:
                return
            sheet_name, start_cell = target
            source = Path(template_path)
            default_suffix = "_filled" + source.suffix.lower()
            output_path = filedialog.asksaveasfilename(
                title="テンプレートへの書き込み結果を別名保存",
                initialdir=str(source.parent),
                initialfile=source.stem + default_suffix,
                defaultextension=source.suffix.lower(),
                filetypes=[("選択した形式", f"*{source.suffix.lower()}")],
            )
            if not output_path:
                return
            if Path(output_path).expanduser().resolve() == source.resolve():
                raise ValueError("テンプレート原本を上書きしないでください。別名で保存してください。")
            if Path(output_path).exists() and not messagebox.askyesno(
                    "上書き確認", f"次のファイルは既に存在します。上書きしますか？\n{output_path}"):
                return
            if Path(output_path).suffix.lower() != source.suffix.lower():
                raise ValueError("テンプレートと同じ拡張子で保存してください（xlsmのマクロ保持のため）。")

            def confirm_overwrite(cells, last_row, last_col):
                return messagebox.askyesno(
                    "既存セルの上書き確認",
                    f"指定範囲に既存データがあります（例: {', '.join(cells)}）。\n"
                    f"書き込み範囲は開始セル{start_cell}から概ね{last_row}行・{last_col}列までです。\n"
                    "この範囲の値を上書きしてよろしいですか？\n"
                    "セルの書式と範囲外の内容は保持します。"
                )

            saved = export_to_excel_template(
                template_path, output_path, sheet_name, start_cell,
                self.last_result, self.last_comps,
                display_digits=self._get_display_digits(),
                confirm_overwrite=confirm_overwrite,
            )
            if saved is None:
                return
            messagebox.showinfo("Excel出力完了", f"テンプレートの指定シートへ出力しました。\nシート: {sheet_name}\n開始セル: {start_cell}\n保存先: {saved}")
        except Exception as exc:
            messagebox.showerror("テンプレート出力エラー", str(exc))

    def clear_db(self):
        for dv, bv in zip(self.d_vars, self.b_vars):
            dv.set("")
            bv.set("")
        self._auto_split_cache.clear()

    def execute(self, save_graphs=False):
        try:
            case_name = self.vars["case"].get().strip() or "Custom"
            TF = read_float_or_default(self.vars["TF"].get(), celsius_to_kelvin(67.0), "原料温度TF")
            TR = read_float_or_default(self.vars["TR"].get(), celsius_to_kelvin(50.0), "レシーバー温度TR")
            dP_pipe = read_float_or_default(self.vars["dP_pipe"].get(), 73.0, "配管圧損")
            dP_tray = read_float_or_default(self.vars["dP_tray"].get(), 47.0, "トレー圧損")
            R_mult = read_float_or_default(self.vars["R_mult"].get(), 1.5, "還流倍率")
            eta = read_float_or_default(self.vars["eta"].get(), 0.8, "塔効率")

            def read_stream_column(stream_key, variables, label):
                unit = self.flow_units[stream_key].get()
                raw = [parse_opt_float(v.get()) for v in variables]
                if unit == "モル分率[-]":
                    if all(value is None for value in raw):
                        return [None] * len(raw)
                    if any(value is None for value in raw):
                        raise ValueError(
                            f"{label}をモル分率で入力する場合、全成分の値を入力してください。"
                        )
                    total = read_float_or_default(
                        self.total_vars[stream_key].get(), 0.0, f"{label}全流量"
                    )
                    if total <= 0:
                        raise ValueError(f"{label}の全流量は正の値にしてください。")
                    if any((not math.isfinite(v)) or v < 0 or v > 1 for v in raw):
                        raise ValueError(f"{label}のモル分率は0～1の有限値で入力してください。")
                    fraction_sum = sum(raw)
                    if not math.isclose(fraction_sum, 1.0, rel_tol=0.0, abs_tol=1e-6):
                        raise ValueError(
                            f"{label}のモル分率合計が1ではありません: {fraction_sum:.10f}"
                        )
                    return [flow_to_kmol_h(v, unit, total) for v in raw]
                result = []
                for value in raw:
                    if value is None:
                        result.append(None)
                    else:
                        result.append(flow_to_kmol_h(value, unit))
                return result

            F_values = read_stream_column("F", self.f_vars, "原料F")
            if any(v is None for v in F_values):
                raise ValueError("原料Fは全成分について入力してください。")
            comps = []
            for base, F_i in zip(BASE_COMPS, F_values):
                if F_i < 0:
                    raise ValueError(f"{base.name}: 原料Fは0以上で入力してください。")
                comps.append(Comp(base.no, base.name, F_i, base.A, base.B, base.C))

            d_values = self._cached_stream_flows("D")
            if d_values is None:
                d_values = read_stream_column("D", self.d_vars, "留出液D")
            w_values = self._cached_stream_flows("W")
            if w_values is None:
                w_values = read_stream_column("W", self.b_vars, "缶出液W")
            d_flow, b_flow = [], []
            for i, comp in enumerate(comps):
                di, wi = d_values[i], w_values[i]
                F_i = comp.F
                if di is None and wi is None:
                    di = F_i * DEFAULT_DISTILLATE_RECOVERY[i]
                    wi = F_i - di
                elif di is not None and wi is None:
                    tol = 1e-6 * max(1.0, F_i)
                    if di < 0 or di > F_i + tol:
                        raise ValueError(f"{comp.name}: 留出流量D_iが原料F_iの範囲外です。")
                    wi = F_i - di
                elif di is None and wi is not None:
                    tol = 1e-6 * max(1.0, F_i)
                    if wi < 0 or wi > F_i + tol:
                        raise ValueError(f"{comp.name}: 缶出流量W_iが原料F_iの範囲外です。")
                    di = F_i - wi
                else:
                    if not all(math.isfinite(v) and v >= 0 for v in (di, wi)):
                        raise ValueError(f"{comp.name}: D_i・W_iは0以上の有限値で入力してください。")
                    tol = 1e-6 * max(1.0, F_i)
                    if abs((di + wi) - F_i) > tol:
                        raise ValueError(
                            f"{comp.name}: D_i+W_i=F_iになっていません "
                            f"(D_i+W_i={di + wi:.8g}, F_i={F_i:.8g})。"
                        )
                d_flow.append(di)
                b_flow.append(wi)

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
            res["input_units"] = {key: self.flow_units[key].get() for key in ("F", "D", "W")}
            if split_mode == "auto":
                # Rounded entry strings are for display only. The cache preserves
                # exact internal flows so the next run is not affected by rounding.
                self._write_cached_stream_flows("D", res["d_flow"])
                self._write_cached_stream_flows("W", res["b_flow"])
            self.last_result = res
            self.last_comps = comps

            summary = [
                f"=== {res['case']} ===",
                f"塔頂温度T1の解法: {'露点型' if res['t1_mode'] == 'dew' else '泡点型'}"
                f" / 分配調整: {'自動（Fenske整合）' if res['split_mode'] == 'auto' else '手動（入力値）'}",
                f"仕様判定: {'OK' if res['spec_ok'] else 'NG'} "
                f"(留出プロパン xD={res['xD_C3']:.6f}, 缶出ブタン合計 xB={res['xB_C4tot']:.6f})",
                "",
                f"原料流量 F = {res['F_tot']:.5f} kmol/h",
                f"留出流量 D = {res['D']:.5f} kmol/h",
                f"缶出流量 B = {res['B']:.5f} kmol/h",
                f"レシーバー：T={res['TR']:.3f} K, P={res['PR']:.3f} kPa",
                f"塔頂：T={res['T1']:.3f} K, P={res['P1']:.3f} kPa",
                f"原料供給位置の代表圧力 P_F={res['PF']:.3f} kPa, T_F={res['TF']:.3f} K",
                "原料温度での各成分蒸気圧 p_Fi [kPa]: " + ", ".join(
                    f"{c.name}={p:.3f}" for c, p in zip(comps, res['p_Fi'])
                ),
                f"塔底：T={res['TW']:.3f} K, P={res['PW']:.3f} kPa",
                "",
                f"Fenske：Sm={res['Sm_2_4']:.4f}, Nm={res['Nm']:.4f}",
                f"Fenskeゼロ流量推算対象: {len(res.get('fenske_zero_estimates', []))}成分（詳細は流れ・組成タブ）",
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
            self.summary_text.insert(tk.END, format_display_notation("\n".join(summary)))

            self.process_text.delete("1.0", tk.END)
            self.process_text.insert(tk.END, format_display_notation(format_calculation_report(res, comps)))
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

            csv_path = self.out_dir / "design_summary_gui_v5.csv"
            csv_res = {k: v for k, v in res.items()
                       if k not in ("q_func", "g_func", "mccabe", "kirkbride", "alphas", "_distillate_flow", "_bottoms_flow", "trace", "split_history", "d_flow", "b_flow")}
            csv_res["kirkbride_ratio"] = (res["kirkbride"]["ratio"] if res["kirkbride"] is not None else "N/A")
            csv_res["mccabe_stages"] = (res["mccabe"]["stages"] if res["mccabe"] is not None else "N/A")
            csv_res["fenske_zero_estimates"] = "; ".join(
                f"No.{item['no']}:{item['zero_side']}={item['estimated_flow']:.10e} kmol/h"
                for item in res.get("fenske_zero_estimates", [])
            ) or "none"
            csv_res["input_units"] = "; ".join(
                f"{key}={self.flow_units[key].get()}" for key in ("F", "D", "W")
            )
            write_header = not csv_path.exists()
            with open(csv_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(csv_res.keys()))
                if write_header:
                    writer.writeheader()
                writer.writerow(csv_res)

            if save_graphs:
                paths = save_plot_files(case_name, res, self.graph_save_dir)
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
