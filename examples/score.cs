public static int Score(int x, int y, bool boost) {
    int n = x + y * 2;
    if (boost && x >= 5) { n = n + 3; }
    else { n = n - 2; }
    return n;
}
