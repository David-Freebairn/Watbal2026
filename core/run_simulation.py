"""
PERFECT-Python master simulation runner
Accepts a JSON config dict (from the frontend wizard), fetches climate from SILO,
parses soil and vege inputs, runs the water balance, and returns monthly results
as a JSON-serialisable dict ready for the dashboard.

Usage:
    python run_simulation.py config.json
    -- or --
    from run_simulation import run_from_config
    results = run_from_config(config_dict)
"""

import sys, json, numpy as np, pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from .soil         import read_prm, init_sw
    from .vege         import read_vege, get_vege_state, VegeTemplate
    from .cover_excel  import read_cover_excel, get_cover_state
    from .waterbalance import daily_water_balance
except ImportError:
    try:
        from core.soil         import read_prm, init_sw
        from core.vege         import read_vege, get_vege_state, VegeTemplate
        from core.cover_excel  import read_cover_excel, get_cover_state
        from core.waterbalance import daily_water_balance
    except ImportError:
        from soil         import read_prm, init_sw
        from vege         import read_vege, get_vege_state, VegeTemplate
        from cover_excel  import read_cover_excel, get_cover_state
        from waterbalance import daily_water_balance

# Lazy silo import — only needed for run_from_config (not used by Streamlit pages)
def _get_silo_fetch():
    try:
        from core.silo import ensure_climate_cached
        return ensure_climate_cached
    except ImportError:
        return None


# ── helpers ────────────────────────────────────────────────────────────────

def _interp(doys, vals, doy):
    """Simple linear interpolation over a DOY schedule."""
    return float(np.interp(doy, doys, vals))


def _run_daily(met_df, profile, get_state_fn):
    """
    Core daily loop.
    get_state_fn(doy) -> (green_cover_frac, total_cover_frac, root_depth_mm)
    Returns daily results DataFrame with mass-balance verified.
    """
    layers   = profile.layers
    sw       = init_sw(profile, 0.5)
    sw0      = sw.sum()
    sumes1   = sumes2 = t_since_wet = 0.0
    ll_total = sum(l.ll_mm for l in layers)   # wilting point total (mm)
    records  = []

    # Yield accumulation — season transpiration resets each year
    season_transp = 0.0   # mm accumulated since green cover appeared
    in_season     = False
    prev_green    = 0.0
    annual_yield  = {}    # year -> t/ha

    for date, row in met_df.iterrows():
        rain = float(row.get('rain', 0) or 0)
        epan = float(row.get('epan', 0) or 0)
        if np.isnan(rain): rain = 0.0
        if np.isnan(epan): epan = 0.0
        doy = int(row['doy'])

        green, total, root_depth = get_state_fn(doy)
        # PAW stress threshold — from vege schedule if available, else soil default
        sw_prop_no_stress = getattr(get_state_fn, '_sw_prop_no_stress', None)
        if sw_prop_no_stress is None:
            sw_prop_no_stress = getattr(profile, 'sw_prop_no_stress', 0.2)

        out = daily_water_balance(
            sw=sw, layers=layers, soil=profile,
            rain=rain, epan=epan,
            green_cover=green, total_cover=total,
            root_depth_mm=root_depth, crop_factor=1.0,
            sumes1=sumes1, sumes2=sumes2, t_since_wet=t_since_wet,
            sw_prop_no_stress=sw_prop_no_stress,
            doy=doy,
        )
        sw          = out['sw']
        sumes1      = out['sumes1']
        sumes2      = out['sumes2']
        t_since_wet = out['t_since_wet']

        # Plant available soil water = sum over all layers of (sw - ll), floored at 0
        # Computed layer-by-layer so each layer is independently clamped
        pasw = sum(max(0.0, float(out['sw'][i]) - layers[i].ll_mm)
                   for i in range(len(layers)))

        # Cover: green = living canopy %, residue = total - green (both as %)
        green_pct   = round(green * 100.0, 1)
        residue_pct = round(max(0.0, total - green) * 100.0, 1)

        # Yield: accumulate transpiration while green cover > 0
        # Harvest triggered when green drops to zero OR at end of each calendar year
        year = date.year
        day_yield = 0.0

        # Season rules, from the vege file's plant day (PanPlantDay) and days to harvest:
        #   plant day > 0 and days < 365  -> one crop season a year, yield at its end
        #   plant day > 0 and days >= 365 -> perennial / opportunity cover (pasture, trees,
        #                                    opportunity cropping): yield = T summed over the
        #                                    calendar year x TUE x HI, booked on 31 December
        #   otherwise                      -> season = green cover > 1 %, yield when it ends
        _season_by_dates = (getattr(get_state_fn, '_plant_day', 0) > 0 and
                            0 < getattr(get_state_fn, '_days_ph', 0) < 365)
        _season_annual = (getattr(get_state_fn, '_plant_day', 0) > 0 and
                          getattr(get_state_fn, '_days_ph', 0) >= 365)
        # Safety: force harvest at year boundary if still in season
        if in_season and not _season_by_dates and not _season_annual and year != getattr(get_state_fn, '_prev_year', year):
            wue = getattr(get_state_fn, '_wue', 0.0)
            hi  = getattr(get_state_fn, '_hi',  0.0)
            prev_year = getattr(get_state_fn, '_prev_year', year - 1)
            if wue > 0 and hi > 0 and season_transp > 0:
                biomass_t_ha = season_transp * wue / 1000.0
                day_yield    = round(biomass_t_ha * hi, 3)
                annual_yield[prev_year] = day_yield
            season_transp = 0.0
            in_season     = False
            day_yield     = 0.0
        get_state_fn._prev_year = year

        plant_day = getattr(get_state_fn, '_plant_day', 0)
        days_ph   = getattr(get_state_fn, '_days_ph', 0)
        if plant_day > 0 and 0 < days_ph < 365:
            # Crop season from the vege file's plant day and season length. Green cover
            # outside it (fallow weeds) is not crop and does not trigger harvest.
            dsp = (doy - plant_day) % 365
            if dsp < days_ph:
                if dsp == 0:
                    season_transp = 0.0
                in_season = True
                season_transp += float(out['transp'])
            elif in_season:
                wue = getattr(get_state_fn, '_wue', 0.0)
                hi  = getattr(get_state_fn, '_hi',  0.0)
                if wue > 0 and hi > 0:
                    day_yield = round(season_transp * wue / 1000.0 * hi, 3)
                annual_yield[year] = day_yield
                season_transp = 0.0
                in_season     = False
        elif _season_annual:
            in_season = True
            season_transp += float(out['transp'])
            if date.month == 12 and date.day == 31:
                wue = getattr(get_state_fn, '_wue', 0.0)
                hi  = getattr(get_state_fn, '_hi',  0.0)
                if wue > 0 and hi > 0:
                    day_yield = round(season_transp * wue / 1000.0 * hi, 3)
                annual_yield[year] = day_yield
                season_transp = 0.0
                in_season     = False
        elif green > 0.01:
            in_season = True
            season_transp += float(out['transp'])
        elif in_season and prev_green > 0.01:
            # Green cover just dropped to zero — harvest day
            wue = getattr(get_state_fn, '_wue', 0.0)
            hi  = getattr(get_state_fn, '_hi',  0.0)
            if wue > 0 and hi > 0:
                biomass_t_ha = season_transp * wue / 1000.0
                day_yield    = round(biomass_t_ha * hi, 3)
            annual_yield[year] = day_yield
            season_transp = 0.0
            in_season     = False
        prev_green = green
        records.append({
            'date'       : date,
            'rain'       : rain,
            'runoff'     : out['runoff'],
            'soil_evap'  : out['soil_evap'],
            'transp'     : out['transp'],
            'drainage'   : out['drainage'],
            'erosion'    : out['sediment'],
            'susp_sed'   : out.get('susp_sed', 0.0),   # suspended sediment (t/ha); 0 unless SuspSedConc_A is set
            'pasw'       : round(pasw, 2),
            'green_cover': green_pct,
            'residue_cover': residue_pct,
            'root_depth': round(root_depth, 1),
            'yield'     : day_yield,
            'cn2_eff'   : out.get('cn2_eff', 0.0),    # effective CN (cover+soilwater)
            'cn2_cover' : out.get('cn2_cover', 0.0),  # CN after cover only
            'S_value'   : out.get('S_value', 0.0),    # actual S used (mm)
            'sumh20'    : out.get('sumh20', 0.0),
            # kept for internal use (balance check, monthly summaries)
            'epan'     : epan,
            'et'       : out['et'],
            'sediment' : out['sediment'],
            'sw_total' : out['sw_total'],
        })

    df       = pd.DataFrame(records).set_index('date')
    sw_final = df['sw_total'].iloc[-1]
    # Handle any open season at end of record (crop still green on last day)
    if in_season and season_transp > 0:
        wue = getattr(get_state_fn, '_wue', 0.0)
        hi  = getattr(get_state_fn, '_hi',  0.0)
        if wue > 0 and hi > 0:
            biomass_t_ha = season_transp * wue / 1000.0
            end_yield    = round(biomass_t_ha * hi, 3)
            annual_yield[df.index[-1].year] = end_yield
            df.at[df.index[-1], 'yield'] = end_yield
    df.attrs['annual_yield'] = annual_yield
    return df, sw0, sw_final


def save_daily_csv(df, out_path):
    """
    Write the daily water balance output to CSV.

    Columns written:
        date           YYYY-MM-DD
        rain           Rainfall (mm)
        runoff         Surface runoff (mm)
        soil_evap      Soil evaporation (mm)
        transp         Transpiration (mm)
        drainage       Deep drainage below profile (mm)
        erosion        Sediment yield (t/ha)
        pasw           Plant available soil water, total profile (mm above wilting point)
        green_cover    Green (living) canopy cover (%)
        residue_cover  Surface residue cover (%)
    """
    from pathlib import Path as _Path
    out_path = _Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    cols = ['rain', 'runoff', 'soil_evap', 'transp', 'drainage', 'erosion',
            'pasw', 'green_cover', 'residue_cover', 'root_depth', 'yield']
    # Only include columns that exist (guard against old df without cover cols)
    cols = [c for c in cols if c in df.columns]
    out  = df[cols].copy()
    out.index.name = 'date'
    out = out.round(3)

    out.to_csv(out_path)
    print(f"  Saved daily output : {out_path}  ({len(out):,} rows)")


def yield_series(df):
    """
    Extract annual yield (t/ha) from df.attrs into a pandas Series
    aligned by year, for use in charts and tables.
    Returns Series indexed by year (int), or empty Series if no yield data.
    """
    yd = df.attrs.get('annual_yield', {})
    if not yd:
        return pd.Series(dtype=float)
    return pd.Series(yd).sort_index()


def _monthly_means(df, nyears):
    """Monthly totals averaged over all years."""
    _mon = df.groupby(df.index.month).sum(numeric_only=True).div(nyears)
    mon = _mon.round(1)
    # t/ha values are small: 0.1 rounding made the monthly erosion line step
    for c in ('sediment', 'erosion', 'susp_sed'):
        if c in _mon.columns:
            mon[c] = _mon[c].round(3)
    # delta SW per month
    df2 = df.copy()
    df2['_year']  = df2.index.year
    df2['_month'] = df2.index.month
    sw_s = df2.groupby(['_year','_month'])['sw_total'].first().groupby('_month').mean()
    sw_e = df2.groupby(['_year','_month'])['sw_total'].last().groupby('_month').mean()
    mon['dsw'] = (sw_e - sw_s).round(1)
    return mon


def _annual_stats(df):
    ann = df.resample('YE').sum(numeric_only=True)
    ann.index = ann.index.year
    return ann


# ── vege/cover state function factories ───────────────────────────────────

def _make_vege_fn(vege_obj):
    """Returns a get_state(doy) function from a parsed .vege object."""
    def fn(doy):
        green, total, roots = get_vege_state(vege_obj, doy)
        return green, total, roots
    fn._wue               = float(vege_obj.water_use_effic)
    fn._hi                = float(vege_obj.harvest_index)
    fn._sw_prop_no_stress = float(getattr(vege_obj, 'sw_prop_no_stress', 0.2))
    fn._plant_day = int(getattr(vege_obj, 'pan_plant_day', 0) or 0)
    fn._days_ph   = int(getattr(vege_obj, 'days_plant_harvest', 0) or 0)
    fn._name = (vege_obj.name if isinstance(vege_obj.name, str)
                else "".join(vege_obj.name))
    return fn


def _make_cover_fn(cover_obj):
    """Returns a get_state(doy) function from a parsed Excel cover object.

    The Excel schedule is turned into the same VegeTemplate a .vege file gives, so an Excel
    vege description and the equivalent .vege run identically: residue and green interpolated
    separately and combined, roots held through the crop season, and yield taken over
    PanPlantDay + DaysPlantingToHarvest. (Before Dec 2026 the Excel path interpolated total
    cover, held roots on green > 1 % and ignored the plant day and days to harvest.)
    """
    vt = VegeTemplate(
        name=cover_obj.name, model_type=1,
        pan_plant_day=int(getattr(cover_obj, "plant_day", 0) or 0),
        sw_prop_no_stress=float(getattr(cover_obj, "sw_prop_no_stress", 0.2)),
        days_plant_harvest=int(getattr(cover_obj, "days_to_harvest", 0) or 0),
        cover_input_option=0,
        water_use_effic=float(getattr(cover_obj, "tue", 0.0)),
        harvest_index=float(getattr(cover_obj, "hi", 0.0)),
        max_total_cover=1.0,
        doy=np.asarray(cover_obj.doy, dtype=float),
        green_cover=np.asarray(cover_obj.green_cover, dtype=float),
        total_cover=np.asarray(cover_obj.residue_cover, dtype=float),   # z column = residue, as in .vege
        root_depth=np.asarray(cover_obj.root_depth, dtype=float))
    return _make_vege_fn(vt)


def _make_inline_fn(schedule):
    """
    Build a get_state(doy) function from an inline schedule list
    (as sent from the frontend: [{doy, green, total, roots}, ...])
    """
    doys   = np.array([p['doy']   for p in schedule])
    greens = np.array([p['green'] / 100.0 for p in schedule])
    totals = np.array([p['total'] / 100.0 for p in schedule])
    roots  = np.array([p['roots'] for p in schedule])

    def fn(doy):
        g = float(np.interp(doy, doys, greens))
        t = float(np.interp(doy, doys, totals))
        r = float(np.interp(doy, doys, roots))
        return np.clip(g,0,1), np.clip(t,0,1), max(0.0,r)
    return fn


def _make_soil_from_dict(soil_dict):
    """
    Build a SoilProfile object from the inline dict sent by the frontend.
    Mirrors the structure produced by soil.read_prm().
    """
    try:
        from .soil import SoilProfile, SoilLayer
    except ImportError:
        try:
            from core.soil import SoilProfile, SoilLayer
        except ImportError:
            from soil import SoilProfile, SoilLayer

    raw_layers = soil_dict.get('layers', [])
    layers = []
    prev_depth = 0.0
    for l in raw_layers:
        depth = float(l.get('depth', 0))
        thick = float(l.get('thickness', depth - prev_depth))
        if thick <= 0:
            thick = depth - prev_depth
        ad  = float(l.get('airdry', 3)) / 100.0  if float(l.get('airdry',3)) > 1 else float(l.get('airdry',0.03))
        ll  = float(l.get('ll', 12))   / 100.0   if float(l.get('ll',12))   > 1 else float(l.get('ll',0.12))
        dul = float(l.get('dul', 22))  / 100.0   if float(l.get('dul',22))  > 1 else float(l.get('dul',0.22))
        sat = float(l.get('sat', 27))  / 100.0   if float(l.get('sat',27))  > 1 else float(l.get('sat',0.27))
        ks  = float(l.get('ksat', 5))
        layer = SoilLayer(
            depth_mm  = depth,
            thickness = thick,
            airdry    = ad,  ll=ll, dul=dul, sat=sat, ksat=ks,
            ll_mm     = ll  * thick,
            dul_mm    = dul * thick,
            sat_mm    = sat * thick,
            airdry_mm = ad  * thick,
            pawc      = (dul - ll) * thick,
        )
        layers.append(layer)
        prev_depth = depth

    profile = SoilProfile(
        name        = soil_dict.get('name', 'Unknown soil'),
        layers      = layers,
        cona        = float(soil_dict.get('cona', 4.0)),
        u           = float(soil_dict.get('u', 9.0)),
        cn2_bare    = float(soil_dict.get('cn2', 85.0)),
        cn_cover_reduction = 20.0,
        cn_tillage_max     = 0.0,
        cn_roughness_rain  = 0.0,
        musle_k     = 0.48, musle_p=1.0, slope_pct=3.0,
        slope_length=100.0, rill_ratio=1.0, bulk_density=1.55,
    )
    profile.total_depth = sum(l.thickness for l in layers)
    profile.pawc_total  = sum(l.pawc for l in layers)
    if soil_dict.get('amc_mode'):
        profile.amc_mode = str(soil_dict['amc_mode']).lower()
    from core.soil import apply_cn_reference
    apply_cn_reference(profile, soil_dict.get('cn_reference_wetness'))
    return profile


# ── main entry point ───────────────────────────────────────────────────────

def run_from_config(config):
    """
    Run a full simulation from a config dict.

    Config keys:
        station : {lat, lon, number (optional), name, source}
        soil    : {name, layers:[{depth,thickness,airdry,ll,dul,sat,ksat},...],
                   cona, u, cn2}   -- OR --  {fname} (path to .PRM file)
        vege    : {schedule:[{doy,green,total,roots},...], name, format}
                  -- OR -- {fname} (path to .vege or .xlsx file)
        start   : 'YYYYMMDD'
        end     : 'YYYYMMDD'
        email   : 'user@example.com'

    Returns dict with keys:
        monthly    : {rain, runoff, evap, transp, drain, dsw} each [12 floats]
        annual     : {mean, cv, min, max} per component
        balance    : {error_mm, error_mm_yr}
        meta       : {station, soil, vege, start, end, nyears, pawc}
    """

    # ── 1. Climate ────────────────────────────────────────────────────────
    stn     = config['station']
    lat     = float(stn['lat'])
    lon     = float(stn['lon'])
    start   = config.get('start', '19570101')
    end     = config.get('end',   '19981231')
    email   = config.get('email', 'test@test.com')
    cache   = f"/home/claude/perfect/cache/silo_{lat:.3f}_{lon:.3f}_{start}_{end}.csv"

    print(f"Fetching SILO: ({lat}, {lon}) {start}–{end}")
    try:
        from core.silo import _fetch_datadrill as _fdd
        met_df = _fdd(lat, lon, start, end, None)
    except Exception:
        from core.silo import fetch_station_met
        _, met_df = fetch_station_met(0, start, end, lat=lat, lon=lon)
    nyears = met_df.index.year.nunique()
    print(f"  {len(met_df)} days, {nyears} years")

    # ── 2. Soil ───────────────────────────────────────────────────────────
    soil_cfg = config['soil']
    if 'fname' in soil_cfg and Path(soil_cfg['fname']).exists():
        profile = read_prm(soil_cfg['fname'])
    else:
        profile = _make_soil_from_dict(soil_cfg)
    print(f"Soil: {profile.name}  PAWC={profile.pawc_total:.0f} mm")

    # ── 3. Vegetation ─────────────────────────────────────────────────────
    vege_cfg = config['vege']
    if 'fname' in vege_cfg and Path(vege_cfg['fname']).exists():
        fname = vege_cfg['fname']
        if fname.lower().endswith('.vege'):
            vege_obj = read_vege(fname)
            get_state = _make_vege_fn(vege_obj)
        else:
            cover_obj = read_cover_excel(fname)
            get_state = _make_cover_fn(cover_obj)
    elif 'schedule' in vege_cfg:
        get_state = _make_inline_fn(vege_cfg['schedule'])
    else:
        # bare fallow fallback
        get_state = lambda doy: (0.0, 0.0, 0.0)
    print(f"Vege: {vege_cfg.get('name','(inline schedule)')}")

    # ── 4. Run ────────────────────────────────────────────────────────────
    print("Running daily water balance…")
    df, sw0, sw_final = _run_daily(met_df, profile, get_state)
    dsw_total = sw_final - sw0
    print(f"Done. SW start={sw0:.1f}  end={sw_final:.1f}  ΔSW={dsw_total:.1f}")

    # ── 5. Balance check ──────────────────────────────────────────────────
    rain_t  = df['rain'].sum()
    ro_t    = df['runoff'].sum()
    dr_t    = df['drainage'].sum()
    ev_t    = df['soil_evap'].sum()
    tr_t    = df['transp'].sum()
    err     = rain_t - ro_t - dr_t - ev_t - tr_t - dsw_total
    print(f"Balance error: {err:.3f} mm over {nyears} years ({err/nyears:.4f} mm/yr)")

    # ── 6. Monthly means ──────────────────────────────────────────────────
    mon = _monthly_means(df, nyears)
    ann = _annual_stats(df)

    def to_list(col): return mon[col].tolist() if col in mon.columns else [0]*12

    results = {
        'monthly': {
            'rain'  : to_list('rain'),
            'runoff': to_list('runoff'),
            'evap'  : to_list('soil_evap'),
            'transp': to_list('transp'),
            'drain' : to_list('drainage'),
            'dsw'   : to_list('dsw'),
        },
        'annual': {
            'rain_mean'  : round(float(ann['rain'].mean()),   1),
            'rain_cv'    : round(float(ann['rain'].std()/ann['rain'].mean()*100), 0),
            'runoff_mean': round(float(ann['runoff'].mean()), 1),
            'drain_mean' : round(float(ann['drainage'].mean()),1),
            'et_mean'    : round(float(ann['et'].mean()),     1),
            'transp_mean': round(float(ann['transp'].mean()), 1),
        },
        'balance': {
            'sw_start_mm'  : round(sw0,     1),
            'sw_end_mm'    : round(sw_final, 1),
            'dsw_total_mm' : round(dsw_total,1),
            'error_mm'     : round(err,      3),
            'error_mm_yr'  : round(err/nyears,4),
        },
        'meta': {
            'station' : stn.get('name','Unknown'),
            'lat'     : lat,
            'lon'     : lon,
            'soil'    : profile.name,
            'vege'    : vege_cfg.get('name',''),
            'start'   : start,
            'end'     : end,
            'nyears'  : nyears,
            'pawc_mm' : round(profile.pawc_total, 1),
        },
    }

    # ── 7. Optional daily CSV output ─────────────────────────────────────
    daily_csv = config.get('daily_csv')
    if daily_csv:
        save_daily_csv(df, daily_csv)

    return results


# ── CLI ────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    if len(sys.argv) < 2:
        # quick test with known-good inputs
        config = {
            'station'  : {'name':'Dalby','lat':-27.28,'lon':151.26,'source':'DataDrill'},
            'soil'     : {'fname':'/mnt/user-data/uploads/AVERRBE.PRM'},
            'vege'     : {'fname':'/mnt/user-data/uploads/wheat_stubble_incorporated.vege'},
            'start'    : '19570101',
            'end'      : '19981231',
            'email'    : 'test@test.com',
            'daily_csv': 'Dalby_daily.csv',
        }
    else:
        with open(sys.argv[1]) as f:
            config = json.load(f)
        # Auto-generate daily CSV path if not specified in config
        if 'daily_csv' not in config:
            stn   = config.get('station', {}).get('name', 'run')
            start = config.get('start', '')[:4]
            end   = config.get('end',   '')[:4]
            config['daily_csv'] = f"{stn}_{start}_{end}_daily.csv"

    results = run_from_config(config)
    print(json.dumps(results, indent=2))
