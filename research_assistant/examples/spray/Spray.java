final class Spray {
    static int[] relay(int copies, boolean completed) {
        int sent = completed && copies > 1 ? copies - copies / 2 : 0;
        return new int[] {copies - sent, sent};
    }
}
