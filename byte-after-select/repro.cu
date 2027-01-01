// A tagged 32-bit word: 16-bit payload, then a 16-bit field whose low byte is the type. A zero word means "use the fallback".
// nvcc -arch=sm_100 repro.cu -o r && ./r                     FAIL
// nvcc -arch=sm_100 -Xptxas -O0 repro.cu -o r0 && ./r0       PASS
#include <cstdint>
#include <cstdio>
#include <cstring>
#define HD __host__ __device__

struct Word { uint16_t payload, info; };

HD uint16_t info_of(uint32_t word) { Word w; memcpy(&w, &word, sizeof w); return w.info; }
HD uint8_t type_of(uint16_t info) { return (uint8_t)info; }

HD uint32_t mix(uint32_t word, uint32_t fallback, uint32_t h) {
    uint32_t type = type_of(info_of(word));
    uint32_t v = word ? word : fallback;
    uint32_t rounds = (h & 3u) + 1u;
    for (uint32_t i = 0; i < rounds; i++) {
        switch (type) {
            case 0: h = h * 3u; break;
            case 1: h += v; break;
            default: h ^= v;
        }
    }
    return h;
}

__global__ void k(const uint32_t* in, uint32_t* out) {
    int i = threadIdx.x;
    out[i] = mix(in[3 * i], in[3 * i + 1], in[3 * i + 2]);
}

int main() {
    const int N = 256;
    uint32_t in[3 * N], got[N], *a, *b;
    for (int i = 0; i < N; i++) { in[3 * i] = i % 4 ? i * 2654435761u : 0u; in[3 * i + 1] = 65536u + i * 7919u; in[3 * i + 2] = i; }
    cudaMalloc(&a, sizeof in); cudaMalloc(&b, sizeof got);
    cudaMemcpy(a, in, sizeof in, cudaMemcpyHostToDevice);
    k<<<1, N>>>(a, b);
    if (cudaMemcpy(got, b, sizeof got, cudaMemcpyDeviceToHost) != cudaSuccess) { printf("CUDA error\n"); return 2; }
    int bad = 0;
    for (int i = 0; i < N; i++) {
        uint32_t want = mix(in[3 * i], in[3 * i + 1], in[3 * i + 2]);
        if (got[i] != want && !bad++) printf("mix(%u, %u, %u): got %u, want %u\n", in[3 * i], in[3 * i + 1], in[3 * i + 2], got[i], want);
    }
    printf("%d of %d wrong: %s\n", bad, N, bad ? "FAIL" : "PASS");
    return bad != 0;
}
