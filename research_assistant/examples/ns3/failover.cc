// Five-node IPv4 global routing test. All sockets are simulated by ns-3.
#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/point-to-point-module.h"
#include <array>
#include <iomanip>
#include <iostream>
#include <stdexcept>

using namespace ns3;

struct Phase {
    unsigned tx = 0, rx = 0;
    unsigned hops[5]{};
    double delay = 0;
};
static Phase phases[3];

static void Observe(unsigned edge, Ptr<const Packet>) {
    int epoch = static_cast<int>(Simulator::Now().GetSeconds()) - 1;
    if (epoch >= 0 && epoch < 3) ++phases[epoch].hops[edge];
}

static void Receive(Ptr<Socket> sink) {
    while (Ptr<Packet> packet = sink->Recv()) {
        uint8_t seq;
        if (packet->CopyData(&seq, 1) != 1 || seq >= 30) throw std::runtime_error("Invalid sequence");
        Phase& phase = phases[seq / 10];
        ++phase.rx;
        phase.delay += (Simulator::Now() - MilliSeconds(1050 + seq * 100)).GetSeconds() * 1000;
    }
}

static void Send(Ptr<Socket> source, uint8_t seq) {
    std::array<uint8_t, 256> payload{};
    payload[0] = seq;
    if (source->Send(Create<Packet>(payload.data(), payload.size())) < 0)
        throw std::runtime_error("UDP transmit failed");
    ++phases[seq / 10].tx;
}

static void Switch(NetDeviceContainer devices, bool enabled) {
    for (unsigned side = 0; side < 2; ++side) {
        auto dev = devices.Get(side);
        auto ip = dev->GetNode()->GetObject<Ipv4>();
        auto index = ip->GetInterfaceForDevice(dev);
        if (enabled) ip->SetUp(index);
        else ip->SetDown(index);
    }
    Ipv4GlobalRoutingHelper::RecomputeRoutingTables();
}

int main() {
    NodeContainer nodes;
    nodes.Create(5);
    InternetStackHelper ip;
    ip.SetIpv6StackInstall(false);
    ip.Install(nodes);
    PointToPointHelper p2p;
    p2p.SetDeviceAttribute("DataRate", StringValue("10Mbps"));
    NetDeviceContainer broken;
    Ipv4Address target;
    const unsigned endpoints[][2] = {{0,1}, {1,3}, {0,2}, {2,3}, {3,4}};
    for (unsigned e = 0; e < 5; ++e) {
        const bool backup = e == 2 || e == 3;
        p2p.SetChannelAttribute("Delay", TimeValue(MilliSeconds(backup ? 6 : 2)));
        auto link = p2p.Install(nodes.Get(endpoints[e][0]), nodes.Get(endpoints[e][1]));
        Ipv4AddressHelper addresses;
        auto network = "10.0." + std::to_string(e + 1) + ".0";
        addresses.SetBase(network.c_str(), "255.255.255.252");
        auto interfaces = addresses.Assign(link);
        for (unsigned side = 0; side < 2; ++side) interfaces.SetMetric(side, backup ? 4 : 1);
        if (!link.Get(0)->TraceConnectWithoutContext("PhyTxBegin", MakeBoundCallback(&Observe, e)))
            throw std::runtime_error("No device trace");
        if (e == 1) broken = link;
        if (e == 4) target = interfaces.GetAddress(1);
    }
    Ipv4GlobalRoutingHelper::PopulateRoutingTables();
    auto sink = Socket::CreateSocket(nodes.Get(4), UdpSocketFactory::GetTypeId());
    auto source = Socket::CreateSocket(nodes.Get(0), UdpSocketFactory::GetTypeId());
    if (sink->Bind(InetSocketAddress(target, 7777)) || source->Connect(InetSocketAddress(target, 7777)))
        return 1;
    sink->SetRecvCallback(MakeCallback(&Receive));
    Simulator::Schedule(Seconds(2), &Switch, broken, false);
    Simulator::Schedule(Seconds(3), &Switch, broken, true);
    for (uint8_t seq = 0; seq < 30; ++seq)
        Simulator::Schedule(MilliSeconds(1050 + seq * 100), &Send, source, seq);
    Simulator::Stop(Seconds(4));
    Simulator::Run();
    Simulator::Destroy();

    // Confirm each edge with an independent device trace before labelling the path.
    for (unsigned i = 0; i < 3; ++i) {
        auto& p = phases[i];
        bool backup = i == 1;
        for (unsigned e = 0; e < 5; ++e) {
            bool expected = e == 4 || ((e == 2 || e == 3) == backup);
            if (p.hops[e] != (expected ? 10U : 0U)) {
                std::cerr << "Unexpected trace " << i << " edge " << e << " count " << p.hops[e];
                return 2;
            }
        }
        if (p.rx != 10 || p.tx != 10) return 3;
        std::cout << p.tx << ' ' << p.rx << ' ' << std::fixed << std::setprecision(6)
                  << p.delay / p.rx << '\n';
    }
}
