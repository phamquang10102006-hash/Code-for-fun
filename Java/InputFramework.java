import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Queue;
import java.util.Scanner;

public final class InputFramework {
    private static final Scanner SCANNER = new Scanner(System.in, StandardCharsets.UTF_8);

    private InputFramework() {
    }

    public static void setupUtf8() {
        System.setOut(new PrintStream(System.out, true, StandardCharsets.UTF_8));
    }

    public static String trimBomAndSpaces(String s) {
        if (s == null) {
            return "";
        }
        String trimmed = s.trim();
        if (trimmed.startsWith("\uFEFF")) {
            trimmed = trimmed.substring(1).trim();
        }
        return trimmed;
    }

    public static Integer readIntRange(String prompt, int minVal, int maxVal) {
        while (true) {
            if (prompt != null && !prompt.isEmpty()) {
                System.out.print(prompt);
                System.out.flush();
            }
            if (!SCANNER.hasNextLine()) {
                return null;
            }
            String cleaned = trimBomAndSpaces(SCANNER.nextLine());
            try {
                int val = Integer.parseInt(cleaned);
                if (val >= minVal && val <= maxVal) {
                    return val;
                }
            } catch (NumberFormatException ignored) {
            }
            System.out.printf("Giá trị không hợp lệ! Vui lòng nhập số nguyên trong [%d, %d].%n", minVal, maxVal);
        }
    }

    private static List<Long> readNTokens(String prompt, int count) {
        List<Long> result = new ArrayList<>(count);
        if (count == 0) {
            return result;
        }
        if (prompt != null && !prompt.isEmpty()) {
            System.out.print(prompt);
            System.out.flush();
        }

        while (result.size() < count) {
            if (!SCANNER.hasNextLine()) {
                return null;
            }
            String cleaned = trimBomAndSpaces(SCANNER.nextLine());
            if (cleaned.isEmpty()) {
                continue;
            }
            String[] tokens = cleaned.split("\\s+");
            for (String tok : tokens) {
                if (result.size() >= count) {
                    break;
                }
                try {
                    result.add(Long.parseLong(tok));
                } catch (NumberFormatException e) {
                    System.out.printf(
                        "Token '%s' không hợp lệ! Vui lòng nhập lại %d phần tử còn lại:%n",
                        tok,
                        count - result.size()
                    );
                    break;
                }
            }
        }
        return result;
    }

    private static List<Long> readLineTokens(String prompt) {
        while (true) {
            if (prompt != null && !prompt.isEmpty()) {
                System.out.print(prompt);
                System.out.flush();
            }
            if (!SCANNER.hasNextLine()) {
                return null;
            }
            String cleaned = trimBomAndSpaces(SCANNER.nextLine());
            List<Long> result = new ArrayList<>();
            if (cleaned.isEmpty()) {
                return result;
            }
            String[] tokens = cleaned.split("\\s+");
            boolean ok = true;
            for (String tok : tokens) {
                try {
                    result.add(Long.parseLong(tok));
                } catch (NumberFormatException e) {
                    System.out.printf("Token '%s' không hợp lệ! Vui lòng nhập lại cả dòng.%n", tok);
                    ok = false;
                    break;
                }
            }
            if (ok) {
                return result;
            }
        }
    }

    /* ==================== 1. MẢNG 1 CHIỀU ==================== */
    public static long[] readArray1D() {
        Integer n = readIntRange("Nhập số phần tử mảng 1 chiều (n >= 0): ", 0, 1_000_000);
        if (n == null || n == 0) {
            return new long[0];
        }
        List<Long> items = readNTokens("Nhập " + n + " phần tử (cách nhau bởi dấu cách hoặc xuống dòng): ", n);
        if (items == null) {
            return new long[0];
        }
        long[] arr = new long[items.size()];
        for (int i = 0; i < items.size(); i++) {
            arr[i] = items.get(i);
        }
        return arr;
    }

    public static void printArray1D(long[] arr) {
        if (arr == null || arr.length == 0) {
            System.out.println("[] (Mảng rỗng)");
            return;
        }
        StringBuilder sb = new StringBuilder("[");
        for (int i = 0; i < arr.length; i++) {
            if (i > 0) {
                sb.append(", ");
            }
            sb.append(arr[i]);
        }
        sb.append("] (size = ").append(arr.length).append(")");
        System.out.println(sb.toString());
    }

    /* ==================== 2. MẢNG 2 CHIỀU ==================== */
    public static long[][] readArray2D() {
        Integer r = readIntRange("Nhập số hàng (rows >= 1): ", 1, 10_000);
        if (r == null) {
            return new long[0][0];
        }
        Integer c = readIntRange("Nhập số cột (cols >= 1): ", 1, 10_000);
        if (c == null) {
            return new long[0][0];
        }

        long[][] mat = new long[r][c];
        for (int i = 0; i < r; i++) {
            List<Long> row = readNTokens("Nhập hàng " + (i + 1) + " (" + c + " phần tử): ", c);
            if (row == null) {
                return new long[0][0];
            }
            for (int j = 0; j < c; j++) {
                mat[i][j] = row.get(j);
            }
        }
        return mat;
    }

    public static void printArray2D(long[][] mat) {
        if (mat == null || mat.length == 0 || mat[0].length == 0) {
            System.out.println("[] (Mảng 2 chiều rỗng)");
            return;
        }
        System.out.printf("Mảng 2 chiều (%d x %d):%n", mat.length, mat[0].length);
        for (long[] row : mat) {
            System.out.print("  ");
            for (long val : row) {
                System.out.printf("%6d ", val);
            }
            System.out.println();
        }
    }

    /* ==================== 3. LIST (List<Long>) ==================== */
    public static List<Long> readList() {
        List<Long> items = readLineTokens("Nhập các phần tử của List (cách nhau bởi dấu cách, Enter trống = rỗng): ");
        return items == null ? new ArrayList<>() : items;
    }

    public static List<Long> readListN() {
        Integer n = readIntRange("Nhập số phần tử của List (n >= 0): ", 0, 1_000_000);
        if (n == null || n == 0) {
            return new ArrayList<>();
        }
        List<Long> items = readNTokens("Nhập " + n + " phần tử cho List: ", n);
        return items == null ? new ArrayList<>() : items;
    }

    public static void printList(List<Long> list) {
        if (list == null || list.isEmpty()) {
            System.out.println("List: [] (rỗng)");
            return;
        }
        StringBuilder sb = new StringBuilder("List (size = ").append(list.size()).append("): ");
        for (int i = 0; i < list.size(); i++) {
            if (i > 0) {
                sb.append(" -> ");
            }
            sb.append(list.get(i));
        }
        sb.append(" -> NULL");
        System.out.println(sb.toString());
    }

    /* ==================== 4. HÀNG ĐỢI (Queue<Long>) ==================== */
    public static Queue<Long> readQueue() {
        List<Long> items = readLineTokens(
            "Nhập các phần tử Hàng đợi từ đầu đến cuối (cách nhau bởi dấu cách, Enter trống = rỗng): "
        );
        return items == null ? new ArrayDeque<>() : new ArrayDeque<>(items);
    }

    public static Queue<Long> readQueueN() {
        Integer n = readIntRange("Nhập số phần tử Hàng đợi (n >= 0): ", 0, 1_000_000);
        if (n == null || n == 0) {
            return new ArrayDeque<>();
        }
        List<Long> items = readNTokens("Nhập " + n + " phần tử cho Hàng đợi: ", n);
        return items == null ? new ArrayDeque<>() : new ArrayDeque<>(items);
    }

    public static void printQueue(Queue<Long> queue) {
        if (queue == null || queue.isEmpty()) {
            System.out.println("Queue: [] (rỗng)");
            return;
        }
        StringBuilder sb = new StringBuilder("Queue (size = ").append(queue.size()).append(", front -> rear): [");
        boolean first = true;
        for (Long val : queue) {
            if (!first) {
                sb.append(" | ");
            }
            sb.append(val);
            first = false;
        }
        sb.append("]");
        System.out.println(sb.toString());
    }
}
