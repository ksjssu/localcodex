#include <iostream>
#include <tuple>
#include <vector>

int nextHop(const std::vector<std::tuple<int, int, bool>>& links);

int main() {
    int failed = 0;
    auto check = [&](const char* name, int actual, int expected) {
        if (actual != expected) {
            std::cerr << name << " expected " << expected << ", got " << actual << '\n';
            ++failed;
        }
    };
    check("cheapest", nextHop({{2, 8, true}, {9, 1, true}}), 9);
    check("failover", nextHop({{2, 8, true}, {9, 1, false}}), 2);
    check("all down", nextHop({{2, 8, false}, {9, 1, false}}), -1);
    check("empty", nextHop({}), -1);
    check("tie", nextHop({{9, 2, true}, {2, 2, true}}), 2);
    check("reversed tie", nextHop({{2, 2, true}, {9, 2, true}}), 2);
    if (failed) return 1;
    std::cout << "PASS: 6 next-hop cases\n";
}
