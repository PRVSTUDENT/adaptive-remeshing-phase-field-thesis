# Proposed batch-release phase diagnostic — design for review only

This is pseudocode, not an executed solver and not a production patch. It is derived from diagnose_1427568_working_set.py. The phase matrix and initial gradient must be reconstructed in a future separately authorized execution. Proposed cap 500 iterations, 1800 seconds, batch <=128, 0 PBS; none is authorized by the present review.

```
fixed = abs(upper - lower) <= 1e-14    # original UEL equality convention
x = clip(base, lower, upper); x[fixed] = lower[fixed]
working_lower = (~fixed) & (x == lower)
working_upper = (~fixed) & (x == upper)
record_initial_full_membership_and_bounds()
for iteration in range(1, 501):
    if elapsed >= 1800: stop('WALL_LIMIT')
    g = g0 + K @ (x - base); lam = -g
    phi = original_uel_phi(x, lam, lower, upper, penalty=1)
    record_full_phi_distribution_and_largest_dofs(phi, x, g, sets)
    if max(abs(phi)) < 1e-12 and exact_feasibility(x): stop('PASS')
    if not finite(x, g, phi): stop('NONFINITE')
    free = ~(fixed | working_lower | working_upper)
    if stationary_on_free(g, free):
        violating = ((working_lower & (g < 0)) | (working_upper & (g > 0)))
        # Rank the true original phi magnitude; ignore zero violations.
        rank = stable_sort(indices(violating & (abs(phi) > 0)),
                           keys=(-abs(phi), node_label))
        release = first(rank, 128); record_pre_release_phi_and_slacks(release)
        if empty(release): stop('NO_RELEASABLE_VIOLATION')
        working_lower[release] = False; working_upper[release] = False
        detect_recurrent_membership_and_state_or_continue()
    else:
        p = restricted_newton(K[free,free], -g[free]); record_linear_residual(p)
        alpha = min(1, first_feasible_blocking_ratio(x,p,lower,upper))
        actual_blockers = all_indices_with_ratio_equal_to_alpha(alpha)
        raw = x + alpha*p; clipped = clip(raw,lower,upper)
        record_every_nonzero_clipping_correction(raw,clipped)
        snap_only_actual_blockers_to_their_corresponding_bounds(clipped)
        record_each_snap_and_actual_accepted_update()
        record_objective_before_and_after_and_directional_derivative()
        if objective_increases_beyond_recorded_roundoff: stop('OBJECTIVE_INCREASE')
        activate_blockers_in_working_sets_even_if_alpha_is_zero()
        if alpha == 0: record_zero_step_reactivation_and_detect_cycle()
        x = clipped
    detect_recurrent_membership_and_exact_state()
record_final_matrix_hash_full_membership_gradient_phi_and_clipping_audit()
```

Restricted stationarity must be explicitly specified and reported as a working-set release trigger, not substituted for the original 1e-12 acceptance gate. Never release the 43 UEL near-equality DOFs. A node at its bound but released for a Newton direction can have zero bound slack: membership and geometry must be recorded separately. Record every activation and release by node label; log the full projected-violation distribution, including counts above 1e-12 and rank ties. Detect cycles only when both state and membership recur; record exact checkpoint and stop without retry. A proposed execution must independently validate the UEL-sign residual against the objective gradient, preserve immutable history and inputs, calculate spectra/hashes, and inspect figure accessibility. No result or convergence is asserted here.
