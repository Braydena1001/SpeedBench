def percentile_rank(value, peers, higher_is_better=True):
    if not peers:
        return 50.0
    numeric_peers = [float(peer) for peer in peers if peer is not None]
    if not numeric_peers:
        return 50.0
    if higher_is_better:
        below = sum(peer < float(value) for peer in numeric_peers)
        equal = sum(peer == float(value) for peer in numeric_peers)
    else:
        below = sum(peer > float(value) for peer in numeric_peers)
        equal = sum(peer == float(value) for peer in numeric_peers)
    return max(0.0, min(100.0, (below + equal * 0.5) * 100.0 /
                       len(numeric_peers)))


def overall_category_score(category_scores):
    if not category_scores:
        return 0.0
    valid = [
        float(score)
        for score in category_scores
        if score is not None
    ]
    if not valid:
        return 0.0
    return sum(valid) / len(valid)
