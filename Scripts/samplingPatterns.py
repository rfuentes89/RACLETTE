# -*- coding: utf-8 -*-
# -----------------------------------------------------------------------------
# RACLETTE · Realistic Synthetic Aortic 4D/5D Flow MRI
# Description : Variable-density radial (VDrad) Cartesian undersampling mask
#               generation for retrospective 4D/5D Flow MRI acceleration
# Version     : 1.0
# Authors     : P. Dirix; S. Buoso; S. Kozerke
# License     : MIT (code) · CC-BY-NC-4.0 (data)
# Repo        : https://gitlab.ethz.ch/ibt-cmr/publications/raclette
# Dataset     : https://doi.org/10.3929/ethz-c-000799752
# Cite        : https://doi.org/10.1007/978-3-031-73281-2_15 (paper)
#               https://doi.org/10.3929/ethz-c-000799752 (dataset)
# -----------------------------------------------------------------------------
import numpy as np


def _generate_vdrad_profile_order(pars, pppha, cards, segs):
    """Pseudo-spiral (golden-angle) view order for one VDrad acquisition.

    Adapted from https://gitlab.ethz.ch/pdirix/Synthetic4DFlowMRI_Tutorial.

    Parameters
    ----------
    pars  : dict – scan parameters (`enc`, `tr`, `cint`, `matrix`, `sgate`,
            `inout`, `free_breathing`, `n_per_spoke`)
    pppha : int  – profiles per cardiac phase
    cards : int  – number of cardiac phases
    segs  : int  – number of encoding segments

    Returns
    -------
    np.ndarray, shape (2, pppha, cards, segs), int16 – (ky, kz) view order

    Notes
    -----
    Each spoke normally has ``round(cint/tr)`` points and sweeps the radius
    linearly between 0 (k-space center) and 1 (edge) -- from 1 to 0 for an
    out-in spiral (`inout=False`), or from 0 to 1 for an in-out spiral
    (`inout=True`). When `free_breathing` is set, each spoke is shortened
    by one point (``n_per_spoke = round(cint/tr) - 1``) and never reaches
    radius 0 (it sweeps between `d_r` and 1 instead) -- the caller
    separately inserts a dedicated k-space-center sample for the point that
    was removed.
    """
    iffe_lut = np.zeros((2, pppha, cards, segs), dtype=np.int16)
    theta_curr = 0.0
    ga_inc = 1.8416
    constSpiralTwist = 1.0

    dimpy = pars['matrix'][1] - 1
    dimpz = pars['matrix'][2] - 1

    mtx = np.zeros((dimpy + 1, dimpz + 1, cards, segs), dtype=np.int16)

    d_r = pars['tr'] / (pars['cint'] - pars['tr'])
    n_per_spoke = pars['n_per_spoke']
    cnt = 0
    pypz0 = 0

    def _spoke_start_radius():
        if pars['inout']:
            return d_r if pars['free_breathing'] else 0.0
        return 1.0

    radius_curr = _spoke_start_radius()

    for seg in range(1, segs + 1):
        for card in range(1, cards + 1):
            for pr in range(1, pppha + 1):
                rr = radius_curr

                if abs(rr) > 0.5 * d_r:
                    rr = rr - d_r * np.random.rand()

                py = round(pars['enc'][1] * np.cos(theta_curr - constSpiralTwist * np.pi * rr / 2) * rr)
                pz = round(pars['enc'][3] * np.sin(theta_curr - constSpiralTwist * np.pi * rr / 2) * rr)

                py_ = int(py - pars['enc'][0])
                pz_ = int(pz - pars['enc'][2])

                if py == 0 and pz == 0 and pypz0 == 0:
                    mtx[py_, pz_, card - 1, seg - 1] += 1
                    pypz0 = 1
                else:
                    r = 1
                    while mtx[py_, pz_, card - 1, seg - 1] > 0:
                        for ppy in range(-r, r + 1):
                            for ppz in range(-r, r + 1):
                                if ppy ** 2 + ppz ** 2 <= r ** 2:
                                    ppy_ = int(py + ppy - pars['enc'][0])
                                    ppz_ = int(pz + ppz - pars['enc'][2])
                                    if 1 <= ppy_ <= dimpy and 1 <= ppz_ <= dimpz and mtx[ppy_, ppz_, card - 1, seg - 1] == 0:
                                        py_ = ppy_
                                        pz_ = ppz_
                                        break

                        r += 1
                        if r >= dimpy:
                            break

                    py = py_ + pars['enc'][0]
                    pz = pz_ + pars['enc'][2]
                    mtx[py_, pz_, card - 1, seg - 1] += 1

                iffe_lut[0, pr - 1, card - 1, seg - 1] = py
                iffe_lut[1, pr - 1, card - 1, seg - 1] = pz

                cnt += 1

                if cnt == n_per_spoke:
                    cnt = 0
                    theta_curr += ga_inc
                    if pars['sgate']:
                        pypz0 = 0
                    radius_curr = _spoke_start_radius()
                else:
                    if pars['inout']:
                        radius_curr += d_r
                    else:
                        radius_curr -= d_r

            cnt = 0
            pypz0 = 0
            radius_curr = _spoke_start_radius()

    return iffe_lut


def generate_vrad_mask(matrix_data, Ru, tr=5, tw=40, free_breathing=False, inout=False,
                       cardiac_std=0.0, resp_var=0.0, resp_period=4000.0, resp_amp_var=0.0):
    """Variable-density radial-like (VDrad) Cartesian undersampling mask.

    Generates a golden-angle, pseudo-spiral Cartesian sampling pattern for
    retrospective undersampling of 4D/5D-flow MRI k-space: fully sampled
    along the readout (x), undersampled in ky-kz, with a different pattern
    per cardiac frame and per encoding segment so that consecutive frames
    sample largely complementary k-space locations (temporal incoherence).
    Adapted from https://gitlab.ethz.ch/pdirix/Synthetic4DFlowMRI_Tutorial.

    Parameters
    ----------
    matrix_data : sequence of 6 int
        [X, Y, Z, cardiac_phases, encoding_segments, breathing_bins]
    Ru : float
        Target undersampling factor (ignoring breathing-bin structure)
    tr : float
        Repetition time [ms]
    tw : float
        Target temporal cardiac-phase interval [ms]
    free_breathing : bool
        If False (default), each spoke acquires ``round(tw/tr)`` VDrad
        points (gated/breath-held acquisition). If True, each spoke
        acquires one fewer VDrad point (``round(tw/tr) - 1``) plus one
        dedicated k-space-center (self-navigator) sample -- see
        `kspace_center_matrix` -- to mimic a free-breathing acquisition.
    inout : bool
        If False (default), each spoke sweeps from the k-space edge to the
        center (out-in spiral); the dedicated free-breathing center sample
        is then the *last* point of the spoke. If True, each spoke sweeps
        from the center to the edge (in-out spiral) and the dedicated
        center sample is the *first* point.
    cardiac_std : float
        Beat-to-beat RR-interval variability as a fraction of the nominal
        RR duration (default 0 -- no jitter). For example, 0.1 gives
        ~10% coefficient of variation, consistent with physiological HRV.
        Each encoding-segment pass draws an independent beat duration from
        N(rr_dur, cardiac_std * rr_dur), clipped to at least one cardiac
        frame. Profiles that would belong to frames beyond n_cardiac_phases
        (long beats) are clipped; short beats leave late diastolic frames
        empty for that heartbeat, naturally producing the late-diastolic
        undersampling seen in vivo.
    resp_var : float
        Breath-to-breath respiratory period variability as a fraction of
        resp_period (default 0 -- fixed period, pure sinusoidal breathing
        curve). For example, 0.2 gives ±20% period variation, implemented
        via continuous-phase integration of a piecewise-linear instantaneous
        period (not per-profile redraw, which would be noise-like).
    resp_period : float
        Nominal respiratory period [ms] (default 4000 → ~0.25 Hz).
    resp_amp_var : float
        Breath-to-breath breathing *depth* (amplitude) variability (default 0
        -- fixed amplitude). For example, 0.1 gives ±10% depth variation via
        a slow sinusoidal envelope at 1/3 of the breathing frequency (matching
        the `computeBreathingSampling` notebook), so shallow breaths do not
        reach the outermost breathing bins. Applied by multiplying `resp_signal`
        by an envelope in ``[1 - 2*resp_amp_var, 1]`` before bin assignment.

    Returns
    -------
    mask : np.ndarray, shape (X, Y, Z, cardiac_phases, encoding_segments, breathing_bins), int
        Sampling count per (ky, kz) location (>0 = sampled), repeated along X
    info : dict
        R : float
            Actual achieved undersampling factor
        index_matrix : np.ndarray, same shape as mask, int
            Acquisition-order index of the line that filled each location
            (1-based; 0 = never sampled).
        kspace_center_matrix : np.ndarray, shape (n_centers, 3), int
            One row per dedicated k-space-center (self-navigator) sample,
            in chronological order, giving its
            ``[cardiac_phase, encoding_segment, breathing_phase]`` indices.
            Empty (shape (0, 3)) when `free_breathing` is False.
        TR, TW : float
            Echoed scan-timing parameters [ms]
        HR : float
            Derived heart rate [bpm]
    """
    matrix = matrix_data[:3]
    respbins = matrix_data[5]
    segs = matrix_data[4]

    cint = round(tw / tr) * tr
    selfgate = 0

    n_cardiac_phases = matrix_data[3]
    hr = 60 / n_cardiac_phases * 1e3 / cint
    rr_dur = 60 / hr * 1e3

    profs = int(n_cardiac_phases * segs * np.prod(matrix[1:3]) / Ru)

    # pppha: VDrad view-order slots per cardiac phase (iffe_lut second dimension).
    # With cardiac jitter, short beats increase the number of VDrad repetitions
    # needed; scale by a 3-sigma worst-case factor.
    jitter_safety = 1.0 / max(1.0 - 3.0 * cardiac_std, 0.1) if cardiac_std > 0 else 1.0
    pppha = int(np.ceil(profs / n_cardiac_phases / segs * jitter_safety) + cint / tr)
    pppha = min(pppha, matrix[1] * matrix[2])

    min_encoding_numbers_P_ORI = int(-np.fix(matrix[1] / 2))
    min_encoding_numbers_S_ORI = int(-np.fix(matrix[2] / 2))

    max_encoding_numbers_P_ORI = min_encoding_numbers_P_ORI + matrix[1] - 1
    max_encoding_numbers_S_ORI = min_encoding_numbers_S_ORI + matrix[2] - 1

    enc = [
        min_encoding_numbers_P_ORI,
        max_encoding_numbers_P_ORI,
        min_encoding_numbers_S_ORI,
        max_encoding_numbers_S_ORI,
    ]

    n_spoke = round(cint / tr)
    n_per_spoke = n_spoke - (1 if free_breathing else 0)

    pars = {
        "enc": enc,
        "tr": tr,
        "cint": cint,
        "matrix": matrix,
        "sgate": selfgate,
        "inout": inout,
        "free_breathing": free_breathing,
        "n_per_spoke": n_per_spoke,
    }

    iffe_lut = _generate_vdrad_profile_order(pars, pppha, n_cardiac_phases, segs)

    # Respiratory motion: continuously-evolving phase obtained by integrating
    # an instantaneous period that varies slowly breath-to-breath via
    # piecewise-linear interpolation (resp_var=0 → pure sinusoid at resp_period).
    #
    # resp_bins / cardiac_curve must cover ALL TRs, including the dedicated
    # center-sample TRs (one extra per spoke when free_breathing=True).
    # Estimate the total TR count conservatively: VDrad TRs + one center per spoke.
    profs_total = int(profs * n_spoke / max(n_per_spoke, 1)) + n_cardiac_phases * segs + 50 \
                  if free_breathing else profs

    n_breaths = int(np.ceil(profs_total * tr / (resp_period * max(1.0 - resp_var, 0.01)))) + 1
    if resp_var > 0:
        breath_periods = resp_period * (1.0 + resp_var * (2.0 * np.random.rand(n_breaths) - 1.0))
    else:
        breath_periods = np.full(n_breaths, resp_period)
    breath_times = np.concatenate(([0.0], np.cumsum(breath_periods)))
    t_ms = np.arange(profs_total) * tr
    inst_period = np.interp(t_ms, breath_times[:-1], breath_periods)
    phase = np.cumsum(tr / inst_period * 2.0 * np.pi)
    resp_signal = -np.sin(phase) ** 2

    # Amplitude modulation: slow sinusoidal envelope at 1/3 the breathing frequency
    # (matches the computeBreathingSampling notebook), simulating varying breathing depth.
    # Envelope ∈ [1 - 2*resp_amp_var, 1]; shallow breaths don't reach outermost bins.
    if resp_amp_var > 0.0:
        amp_phase = np.arange(profs_total) * (tr / (resp_period * 3.0)) * 2.0 * np.pi
        amplitude_envelope = 1.0 - resp_amp_var * (1.0 - np.sin(amp_phase))
        resp_signal = resp_signal * amplitude_envelope

    resp_bins = np.digitize(resp_signal, np.linspace(-1.0, 0.0, respbins + 1)) - 1
    resp_bins[resp_bins == respbins] -= 1
    resp_bins = (respbins - 1) - resp_bins   # flip: bin 0 = end-expiration, bin N-1 = end-inspiration

    center_py_idx = -min_encoding_numbers_P_ORI
    center_pz_idx = -min_encoding_numbers_S_ORI

    mtx = np.zeros((matrix[1], matrix[2], n_cardiac_phases, segs, respbins), dtype=int)
    index_mtx = np.zeros_like(mtx)
    kspace_center_list = []
    center_prof_indices_list = []
    cardiac_curve = np.zeros(profs_total, dtype=int)

    rng = np.random.default_rng()
    # prof_vrad counts VDrad-only TRs (stopping condition and R denominator).
    # prof_tr  counts ALL TRs including dedicated center samples; used as the
    # time index into resp_bins / cardiac_curve / index_mtx.
    prof_vrad = 0
    prof_tr = 0
    vrad_beat = 0

    while prof_vrad < profs:
        vrad_beat += 1
        cnts = (vrad_beat - 1) * n_per_spoke + 1

        for seg in range(segs):
            if prof_vrad >= profs:
                break

            if cardiac_std > 0.0:
                rr_curr = rr_dur * (1.0 + rng.normal(0.0, cardiac_std))
                rr_curr = max(rr_curr, cint)
            else:
                rr_curr = rr_dur
            n_frames = min(round(rr_curr / cint), n_cardiac_phases)

            for card in range(n_frames):
                if prof_vrad >= profs:
                    break

                # in-out: dedicated center sample occupies its own TR *before* the spoke.
                if free_breathing and inout:
                    rbin = resp_bins[prof_tr]
                    cardiac_curve[prof_tr] = card
                    mtx[center_py_idx, center_pz_idx, card, seg, rbin] += 1
                    index_mtx[center_py_idx, center_pz_idx, card, seg, rbin] = prof_tr + 1
                    kspace_center_list.append((card, seg, rbin))
                    center_prof_indices_list.append(prof_tr)
                    prof_tr += 1

                spoke_complete = True
                for j in range(n_per_spoke):
                    if prof_vrad >= profs:
                        spoke_complete = False
                        break

                    cntr = cnts + j
                    if cntr >= pppha:
                        prof_vrad = profs
                        spoke_complete = False
                        break

                    rbin = resp_bins[prof_tr]
                    cardiac_curve[prof_tr] = card

                    py_number = iffe_lut[0, cntr, card, seg]
                    pz_number = iffe_lut[1, cntr, card, seg]
                    py_idx = py_number - min_encoding_numbers_P_ORI
                    pz_idx = pz_number - min_encoding_numbers_S_ORI

                    mtx[py_idx, pz_idx, card, seg, rbin] += cntr
                    index_mtx[py_idx, pz_idx, card, seg, rbin] = prof_tr + 1

                    prof_vrad += 1
                    prof_tr += 1

                # out-in: dedicated center sample occupies its own TR *after* the spoke.
                # Only emitted when the spoke completed all n_per_spoke VDrad points.
                if free_breathing and not inout and spoke_complete:
                    rbin = resp_bins[prof_tr]
                    cardiac_curve[prof_tr] = card
                    mtx[center_py_idx, center_pz_idx, card, seg, rbin] += 1
                    index_mtx[center_py_idx, center_pz_idx, card, seg, rbin] = prof_tr + 1
                    kspace_center_list.append((card, seg, rbin))
                    center_prof_indices_list.append(prof_tr)
                    prof_tr += 1

                if prof_vrad >= profs:
                    break

            if prof_vrad >= profs:
                break

    # Trim to the actual number of TRs acquired.
    cardiac_curve = cardiac_curve[:prof_tr]

    R = np.prod(matrix[1:3]) * n_cardiac_phases * segs / prof_vrad

    info = {
        'R': R,
        'index_matrix': np.repeat(index_mtx[np.newaxis, ...], matrix[0], axis=0),
        'kspace_center_matrix': np.array(kspace_center_list, dtype=int).reshape(-1, 3),
        'cardiac_curve': cardiac_curve,                                           # cardiac frame per TR, shape (prof_tr,)
        'resp_curve': resp_bins[:prof_tr],                                        # breathing bin per TR,  shape (prof_tr,)
        'center_prof_indices': np.array(center_prof_indices_list, dtype=int),     # TR indices of center samples
        'TR': tr,
        'TW': tw,
        'HR': hr,
    }

    return np.repeat(mtx[np.newaxis, ...], matrix[0], axis=0), info
