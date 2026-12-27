import java.util.Arrays;

final class Check {
    static void check(int copies, boolean completed, int sender, int receiver) {
        int[] expected = {sender, receiver};
        int[] actual = Spray.relay(copies, completed);
        if (!Arrays.equals(actual, expected)) {
            throw new AssertionError("relay(" + copies + ", " + completed + ") expected "
                + Arrays.toString(expected) + ", got " + Arrays.toString(actual));
        }
    }

    public static void main(String[] args) {
        check(4, true, 2, 2);
        check(1, true, 1, 0);
        check(5, false, 5, 0);
        check(5, true, 3, 2);
        System.out.println("PASS: 4 relay cases");
    }
}
