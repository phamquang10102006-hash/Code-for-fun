import java.io.PrintStream;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Scanner;
import java.util.Set;

public class PascalTriangle {
    private final int n;
    private final BigInteger[][] rows;
    private BigInteger maxVal;

    public PascalTriangle(int n) {
        this.n = n;
        this.rows = new BigInteger[n][];
        this.maxVal = BigInteger.ONE;

        for (int i = 0; i < n; i++) {
            rows[i] = new BigInteger[i + 1];
            rows[i][0] = BigInteger.ONE;
            rows[i][i] = BigInteger.ONE;
            for (int j = 1; j < i; j++) {
                BigInteger val = rows[i - 1][j - 1].add(rows[i - 1][j]);
                rows[i][j] = val;
                if (val.compareTo(maxVal) > 0) {
                    maxVal = val;
                }
            }
        }
    }

    private static void printComplexityAndTime(String timeComp, String spaceComp, long elapsedNs) {
        double elapsedMs = elapsedNs / 1_000_000.0;
        double elapsedUs = elapsedNs / 1_000.0;
        System.out.println("--------------------------------------------------");
        System.out.println("Độ phức tạp thời gian : " + timeComp);
        System.out.println("Độ phức tạp không gian: " + spaceComp);
        System.out.printf(Locale.US, "Thời gian chạy        : %.4f ms (%.2f us)%n", elapsedMs, elapsedUs);
        System.out.println("--------------------------------------------------");
    }

    public long feature1Print(boolean showStats) {
        System.out.printf("%n[1] TAM GIÁC PASCAL (%d hàng):%n%n", n);
        long start = System.nanoTime();

        int maxDigits = maxVal.toString().length();
        int slot = ((maxDigits + 1) % 2 == 0) ? (maxDigits + 1) : (maxDigits + 2);
        int step = slot / 2;

        StringBuilder sb = new StringBuilder(n * n * slot);
        for (int i = 0; i < n; i++) {
            int prefix = (n - 1 - i) * step;
            for (int p = 0; p < prefix; p++) {
                sb.append(' ');
            }
            for (int j = 0; j <= i; j++) {
                String numStr = rows[i][j].toString();
                int leftPad = (slot - numStr.length()) / 2;
                int rightPad = slot - numStr.length() - leftPad;
                for (int p = 0; p < leftPad; p++) {
                    sb.append(' ');
                }
                sb.append(numStr);
                for (int p = 0; p < rightPad; p++) {
                    sb.append(' ');
                }
            }
            sb.append('\n');
        }
        System.out.print(sb.toString());

        long elapsedNs = System.nanoTime() - start;
        if (showStats) {
            System.out.println();
            printComplexityAndTime("O(n^2)", "O(n^2) (lưu tam giác & đệm chuỗi in)", elapsedNs);
        }
        return elapsedNs;
    }

    public long feature2RowSum(int k, boolean showStats) {
        long start = System.nanoTime();
        BigInteger sum = BigInteger.ZERO;
        BigInteger[] row = rows[k - 1];
        for (BigInteger val : row) {
            sum = sum.add(val);
        }
        long elapsedNs = System.nanoTime() - start;

        System.out.printf("%n[2] Tổng các phần tử tại hàng %d (hàng 1 là đỉnh [1]) = %s%n", k, sum.toString());
        if (showStats) {
            printComplexityAndTime("O(k) (tối đa O(n))", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsedNs);
        }
        return elapsedNs;
    }

    public long feature3CountValue(BigInteger targetL, boolean showStats) {
        long start = System.nanoTime();
        long count = 0;
        for (int i = 0; i < n; i++) {
            for (int j = 0; j <= i; j++) {
                if (rows[i][j].equals(targetL)) {
                    count++;
                }
            }
        }
        long elapsedNs = System.nanoTime() - start;

        System.out.printf("%n[3] Số lần xuất hiện của số %s trong tam giác = %d%n", targetL.toString(), count);
        if (showStats) {
            printComplexityAndTime("O(n^2)", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsedNs);
        }
        return elapsedNs;
    }

    public long feature4Fibonacci(boolean showStats) {
        long start = System.nanoTime();

        List<BigInteger> fibs = new ArrayList<>();
        if (maxVal.compareTo(BigInteger.ONE) >= 0) {
            fibs.add(BigInteger.ONE);
        }
        BigInteger a = BigInteger.ONE;
        BigInteger b = BigInteger.valueOf(2);
        while (b.compareTo(maxVal) <= 0) {
            fibs.add(b);
            BigInteger next = a.add(b);
            a = b;
            b = next;
        }

        boolean[] found = new boolean[fibs.size()];
        for (int i = 0; i < n; i++) {
            for (int j = 0; j <= i / 2; j++) {
                int idx = Collections.binarySearch(fibs, rows[i][j]);
                if (idx >= 0) {
                    found[idx] = true;
                }
            }
        }

        long elapsedNs = System.nanoTime() - start;

        List<String> result = new ArrayList<>();
        for (int i = 0; i < fibs.size(); i++) {
            if (found[i]) {
                result.add(fibs.get(i).toString());
            }
        }

        System.out.println("\n[4] Dãy số Fibonacci đang có trong tam giác Pascal:");
        System.out.println("    " + String.join(", ", result) + "  (Tổng cộng: " + result.size() + " số)");
        if (showStats) {
            printComplexityAndTime("O(n^2 * log(n))", "O(n) phụ trợ (O(n^2) lưu tam giác)", elapsedNs);
        }
        return elapsedNs;
    }

    public long feature5TotalSum(boolean showStats) {
        long start = System.nanoTime();
        BigInteger total = BigInteger.ZERO;
        for (int i = 0; i < n; i++) {
            for (int j = 0; j <= i; j++) {
                total = total.add(rows[i][j]);
            }
        }
        long elapsedNs = System.nanoTime() - start;

        System.out.printf("%n[5] Tổng tất cả các phần tử trong tam giác Pascal = %s%n", total.toString());
        if (showStats) {
            printComplexityAndTime("O(n^2)", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsedNs);
        }
        return elapsedNs;
    }

    public long feature6DistinctCount(boolean showStats) {
        long start = System.nanoTime();
        Set<BigInteger> uniqueVals = new HashSet<>();
        for (int i = 0; i < n; i++) {
            for (int j = 0; j <= i / 2; j++) {
                uniqueVals.add(rows[i][j]);
            }
        }
        int distinct = uniqueVals.size();
        long elapsedNs = System.nanoTime() - start;

        System.out.printf("%n[6] Số lượng số khác nhau tồn tại trong tam giác = %d%n", distinct);
        if (showStats) {
            printComplexityAndTime("O(n^2) trung bình", "O(n^2) phụ trợ", elapsedNs);
        }
        return elapsedNs;
    }

    public void feature7RunAll(Scanner sc) {
        Integer k = readIntRange(sc, "Nhập chỉ số hàng k cho chức năng 2 (1.." + n + "): ", 1, n);
        if (k == null) {
            return;
        }
        BigInteger targetL = readBigIntNonNeg(sc, "Nhập số L cần đếm cho chức năng 3: ");
        if (targetL == null) {
            return;
        }

        System.out.println("\n=== THỰC HIỆN TOÀN BỘ TỪ 1 TỚI 6 ===");
        long totalNs = 0L;
        totalNs += feature1Print(false);
        totalNs += feature2RowSum(k, false);
        totalNs += feature3CountValue(targetL, false);
        totalNs += feature4Fibonacci(false);
        totalNs += feature5TotalSum(false);
        totalNs += feature6DistinctCount(false);

        System.out.println("\n[7] TỔNG KẾT TOÀN BỘ (1 -> 6):");
        printComplexityAndTime("O(n^2 * log(n))", "O(n^2)", totalNs);
    }

    private static String cleanLine(String s) {
        if (s == null) {
            return "";
        }
        String trimmed = s.trim();
        if (trimmed.startsWith("\uFEFF")) {
            trimmed = trimmed.substring(1).trim();
        }
        return trimmed;
    }

    private static Integer readIntRange(Scanner sc, String prompt, int minVal, int maxVal) {
        while (true) {
            System.out.print(prompt);
            System.out.flush();
            if (!sc.hasNextLine()) {
                return null;
            }
            String s = cleanLine(sc.nextLine());
            try {
                int val = Integer.parseInt(s);
                if (val >= minVal && val <= maxVal) {
                    return val;
                }
            } catch (NumberFormatException ignored) {
            }
            System.out.printf("Giá trị không hợp lệ! Vui lòng nhập số nguyên trong khoảng [%d, %d].%n", minVal, maxVal);
        }
    }

    private static BigInteger readBigIntNonNeg(Scanner sc, String prompt) {
        while (true) {
            System.out.print(prompt);
            System.out.flush();
            if (!sc.hasNextLine()) {
                return null;
            }
            String s = cleanLine(sc.nextLine());
            try {
                BigInteger val = new BigInteger(s);
                if (val.compareTo(BigInteger.ZERO) >= 0) {
                    return val;
                }
            } catch (NumberFormatException ignored) {
            }
            System.out.println("Vui lòng nhập một số nguyên không âm hợp lệ!");
        }
    }

    public static void main(String[] args) {
        System.setOut(new PrintStream(System.out, true, StandardCharsets.UTF_8));
        Scanner sc = new Scanner(System.in, StandardCharsets.UTF_8);

        System.out.println("==================================================");
        System.out.println("      CHƯƠNG TRÌNH TAM GIÁC PASCAL (Java)");
        System.out.println("==================================================");

        while (true) {
            Integer nObj = readIntRange(
                sc,
                "\nNhập số hàng (chiều cao, số tầng) tam giác Pascal (>= 1, nhập 0 để thoát): ",
                0,
                5000
            );
            if (nObj == null || nObj == 0) {
                System.out.println("Tạm biệt!");
                break;
            }
            int n = nObj;

            long buildStart = System.nanoTime();
            PascalTriangle pt = new PascalTriangle(n);
            double buildMs = (System.nanoTime() - buildStart) / 1_000_000.0;
            System.out.printf(
                Locale.US,
                "Đã khởi tạo tam giác Pascal %d tầng (Thời gian tạo: %.4f ms, Độ phức tạp: O(n^2)).%n",
                n,
                buildMs
            );

            boolean back = false;
            while (!back) {
                System.out.printf("%n--- MENU CHỨC NĂNG (n = %d) ---%n", n);
                System.out.println("1. In ra tam giác Pascal đúng hình tam giác");
                System.out.println("2. Tính tổng tại 1 hàng k");
                System.out.println("3. Đếm số lần xuất hiện của 1 số L");
                System.out.println("4. In ra dãy số Fibonacci đang có trong tam giác");
                System.out.println("5. Tính tổng của tam giác này");
                System.out.println("6. Số lượng số khác nhau tồn tại trong tam giác");
                System.out.println("7. Thực hiện toàn bộ từ 1 tới 6");
                System.out.println("0. Quay lại (nhập lại số hàng / thoát)");

                Integer choice = readIntRange(sc, "Chọn chức năng (0..7): ", 0, 7);
                if (choice == null) {
                    return;
                }

                switch (choice) {
                    case 1:
                        pt.feature1Print(true);
                        break;
                    case 2: {
                        Integer k = readIntRange(sc, "Nhập chỉ số hàng k (1.." + n + ", hàng 1 là đỉnh [1]): ", 1, n);
                        if (k != null) {
                            pt.feature2RowSum(k, true);
                        }
                        break;
                    }
                    case 3: {
                        BigInteger targetL = readBigIntNonNeg(sc, "Nhập số L cần đếm: ");
                        if (targetL != null) {
                            pt.feature3CountValue(targetL, true);
                        }
                        break;
                    }
                    case 4:
                        pt.feature4Fibonacci(true);
                        break;
                    case 5:
                        pt.feature5TotalSum(true);
                        break;
                    case 6:
                        pt.feature6DistinctCount(true);
                        break;
                    case 7:
                        pt.feature7RunAll(sc);
                        break;
                    case 0:
                        back = true;
                        break;
                }
            }
        }
    }
}
