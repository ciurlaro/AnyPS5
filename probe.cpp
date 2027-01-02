#include <arpa/inet.h>
#include <netinet/in.h>
#include <poll.h>
#include <sched.h>
#include <sys/socket.h>
#include <unistd.h>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <thread>
#define CHECK(...) do { if (!(__VA_ARGS__)) { std::printf("probe setup failed line %d\n", __LINE__); std::exit(2); } } while (0)
static void Pin(int cpu) { cpu_set_t set; CPU_ZERO(&set); CPU_SET(cpu, &set); CHECK(sched_setaffinity(0, sizeof(set), &set) == 0); }
int main(int argc, char** argv) {
    const bool migrate = argc > 1 && std::strcmp(argv[1], "migrate") == 0;
    const int seconds = argc > 2 ? std::atoi(argv[2]) : 60;
    const int listener = ::socket(AF_INET, SOCK_STREAM, 0);
    sockaddr_in address{};
    address.sin_family = AF_INET;
    address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    socklen_t length = sizeof(address);
    CHECK(::bind(listener, reinterpret_cast<sockaddr*>(&address), length) == 0 && ::listen(listener, 4) == 0);
    CHECK(::getsockname(listener, reinterpret_cast<sockaddr*>(&address), &length) == 0);
    long rounds = 0, urgentFirst = 0, worst = 0;
    const auto end = std::chrono::steady_clock::now() + std::chrono::seconds(seconds);
    while (std::chrono::steady_clock::now() < end) {
        const int peer = ::socket(AF_INET, SOCK_STREAM, 0);
        CHECK(::connect(peer, reinterpret_cast<sockaddr*>(&address), sizeof(address)) == 0);
        const int own = ::accept(listener, nullptr, nullptr);
        CHECK(own >= 0);
        std::thread sender([&] {
            if (migrate) Pin(static_cast<int>(rounds % 4));
            CHECK(::send(peer, "ab", 2, 0) == 2);
            if (migrate) Pin(static_cast<int>((rounds + 1) % 4));
            CHECK(::send(peer, "u", 1, MSG_OOB) == 1);
        });
        pollfd urgent{own, POLLPRI, 0};
        CHECK(::poll(&urgent, 1, 5000) == 1);
        sender.join();
        pollfd both{own, POLLIN | POLLPRI, 0};
        CHECK(::poll(&both, 1, 0) >= 0);
        ++rounds;
        if ((both.revents & POLLIN) == 0) {
            ++urgentFirst;
            const auto seen = std::chrono::steady_clock::now();
            pollfd normal{own, POLLIN, 0};
            CHECK(::poll(&normal, 1, 5000) == 1);
            const long waited = std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now() - seen).count();
            if (waited > worst) worst = waited;
        }
        ::close(peer);
        ::close(own);
    }
    std::printf("RESULT probe %s: urgent before normal in %ld of %ld rounds, longest wait for the normal data %ld us\n", migrate ? "migrate" : "plain", urgentFirst, rounds, worst);
}
