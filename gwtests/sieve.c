#define FLAGS ((volatile unsigned int *)0)
#define N 700
#define REPS 50
#define RESULT ((volatile unsigned int *)800)

int main(void) {
    for (int rep = 0; rep < REPS; rep++) {
        for (int i = 0; i < N; i++)
            FLAGS[i >> 5] |= (1u << (i & 31));
        FLAGS[0] &= ~1u;
        FLAGS[0] &= ~2u;
        for (int i = 2; i < N; i++) {
            if ((FLAGS[i >> 5] >> (i & 31)) & 1u) {
                for (int j = i + i; j < N; j += i)
                    FLAGS[j >> 5] &= ~(1u << (j & 31));
            }
        }
        unsigned int count = 0;
        for (int i = 0; i < N; i++)
            if ((FLAGS[i >> 5] >> (i & 31)) & 1u)
                count++;
        *RESULT = count;
    }
    return 0;
}
