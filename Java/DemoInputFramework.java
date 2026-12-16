import java.util.List;
import java.util.Queue;

public class DemoInputFramework {
    public static void main(String[] args) {
        InputFramework.setupUtf8();

        System.out.println("==================================================");
        System.out.println("    DEMO KHUNG NHẬP DỮ LIỆU TÁI SỬ DỤNG (Java)");
        System.out.println("==================================================");

        while (true) {
            System.out.println("\n1. Nhập & in Mảng 1 chiều (long[])");
            System.out.println("2. Nhập & in Mảng 2 chiều (long[][])");
            System.out.println("3. Nhập & in List (List<Long>)");
            System.out.println("4. Nhập & in Hàng đợi (Queue<Long>)");
            System.out.println("0. Thoát");

            Integer choice = InputFramework.readIntRange("Chọn dạng dữ liệu (0..4): ", 0, 4);
            if (choice == null || choice == 0) {
                System.out.println("Tạm biệt!");
                break;
            }

            switch (choice) {
                case 1: {
                    long[] arr = InputFramework.readArray1D();
                    System.out.print("Kết quả: ");
                    InputFramework.printArray1D(arr);
                    break;
                }
                case 2: {
                    long[][] mat = InputFramework.readArray2D();
                    InputFramework.printArray2D(mat);
                    break;
                }
                case 3: {
                    List<Long> list = InputFramework.readList();
                    InputFramework.printList(list);
                    break;
                }
                case 4: {
                    Queue<Long> q = InputFramework.readQueue();
                    InputFramework.printQueue(q);
                    break;
                }
            }
        }
    }
}
