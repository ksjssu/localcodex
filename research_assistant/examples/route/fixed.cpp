#include <tuple>
#include <vector>

int nextHop(const std::vector<std::tuple<int, int, bool>>& links) {
    int best = -1, bestCost = 0;
    for (auto [id, cost, active] : links) {
        if (!active) continue;
        if (best == -1 || cost < bestCost || (cost == bestCost && id < best)) {
            best = id;
            bestCost = cost;
        }
    }
    return best;
}
