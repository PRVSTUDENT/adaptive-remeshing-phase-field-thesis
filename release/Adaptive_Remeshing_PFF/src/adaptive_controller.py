"""Sequencing contract for future scientifically qualified benchmark adapters.

This module does not supply solver adapters or establish scientific acceptance.
Do not use the test doubles as numerical evidence. Each adapter must perform the
actual numerical operations and evaluate the frozen formulation-specific gates.
"""

class AdaptiveWorkflowError(RuntimeError):
    pass


def _require_gates(stage, report, required):
    if not isinstance(report, dict):
        raise AdaptiveWorkflowError('%s did not return a gate report' % stage)
    gates = report.get('gates')
    if not isinstance(gates, dict):
        raise AdaptiveWorkflowError('%s gate report missing gates' % stage)
    missing = [key for key in required if gates.get(key) is not True]
    if missing:
        raise AdaptiveWorkflowError('%s gates failed or missing: %s' % (stage, ', '.join(missing)))


def run_adaptive_cycles(adapter, config):
    """Sequence real adapter operations; never advance before Hold gates pass.

    This is an offline-tested orchestration contract. No production adapter is
    qualified or registered yet. Adapters define numerical calculations, gate
    thresholds and extraction; the controller never infers a PASS from exit 0.
    """
    max_cycles = config.get('max_cycles')
    if isinstance(max_cycles, bool) or not isinstance(max_cycles, int) or max_cycles < 1:
        raise AdaptiveWorkflowError('max_cycles must be a positive integer')
    adapter.validate_config(config)
    donor = adapter.solve_initial(config)
    records = []
    for index in range(1, max_cycles + 1):
        state = adapter.extract_state(donor)
        marking = adapter.evaluate_indicator(state, config)
        if adapter.termination_reached(state, marking, config):
            return {'status': 'TERMINATED', 'cycles': records}
        receiver = adapter.remesh(state, marking, config)
        transfer = adapter.transfer_state(state, receiver, config)
        _require_gates('transfer', transfer, ('mesh_changed', 'coverage', 'irreversibility', 'mesh_quality'))
        deck = adapter.build_receiver_deck(state, receiver, transfer, config)
        hold = adapter.solve_hold(deck, state, config)
        hold_report = adapter.audit_hold(state, receiver, transfer, hold, config)
        _require_gates('hold', hold_report, ('solver', 'load_match', 'reaction_force_continuity', 'irreversibility', 'equilibrium'))
        advanced = adapter.solve_advance(hold, config)
        advance_report = adapter.audit_advance(state, receiver, advanced, config)
        _require_gates('advance', advance_report, ('solver', 'irreversibility', 'equilibrium', 'history_coverage'))
        records.append({'cycle': index, 'transfer': transfer, 'hold': hold_report, 'advance': advance_report})
        donor = advanced
    return {'status': 'MAX_CYCLES_REACHED', 'cycles': records}
