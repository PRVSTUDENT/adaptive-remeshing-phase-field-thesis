"""Structural benchmark configuration validation, not scientific qualification."""
import math
from pathlib import Path

EXPECTED_IDS = {'Case_1':'Case_1', 'Case_2':'Case_2', 'Case_3':'Case_3', 'Case_4':'Case_5'}


def validate_config(config, case, package_root):
    if case not in EXPECTED_IDS or config.get('release_id') != case or config.get('internal_repo_id') != EXPECTED_IDS[case]:
        raise ValueError('Benchmark identity mismatch')
    def number(value, name, low, high=None):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= low or (high is not None and value >= high):
            raise ValueError('Invalid %s' % name)
        return float(value)
    geometry = config['geometry_mm']
    width = number(geometry['width'], 'width', 0)
    height = number(geometry['height'], 'height', 0)
    number(geometry['thickness'], 'thickness', 0)
    material = config['material']
    for key in ('E_kN_mm2', 'Gc_kN_mm', 'l0_mm', 'k_res'):
        number(material[key], key, 0)
    nu = material['nu']
    if isinstance(nu, bool) or not isinstance(nu, (int, float)) or not math.isfinite(nu) or not -1.0 < nu < .5:
        raise ValueError('Invalid Poisson ratio')
    if not isinstance(material['plane_strain'], bool):
        raise ValueError('plane_strain must be boolean')
    holes = geometry['holes']
    if not isinstance(holes, list): raise ValueError('holes must be a list')
    if 'hole_count' in geometry and geometry['hole_count'] != len(holes): raise ValueError('hole count mismatch')
    for hole in holes:
        radius = number(hole['radius_mm'], 'hole radius', 0)
        x = number(hole['x_mm'], 'hole x', 0, width)
        y = number(hole['y_mm'], 'hole y', 0, height)
        if x-radius < 0 or y-radius < 0 or x+radius > width or y+radius > height:
            raise ValueError('Hole outside plate')
    if not isinstance(config.get('implementations'), dict) or not config['implementations']:
        raise ValueError('No implementations')
    root = Path(package_root).resolve()
    for impl in config['implementations'].values():
        for key in ('uel', 'uel_virgin', 'uel_incr_u', 'initial_inp', 'inp'):
            rel = impl.get(key)
            if rel:
                path = (root / rel).resolve()
                if root not in path.parents or not path.is_file():
                    raise ValueError('Missing or non-portable %s: %s' % (key, rel))
    return True
