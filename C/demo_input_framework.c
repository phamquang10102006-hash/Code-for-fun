#include "input_framework.h"

int main(void) {
    if_setup_utf8();

    printf("==================================================\n");
    printf("      DEMO KHUNG NHẬP DỮ LIỆU TÁI SỬ DỤNG (C)\n");
    printf("==================================================\n");

    while (true) {
        printf("\n1. Nhập & in Mảng 1 chiều\n");
        printf("2. Nhập & in Mảng 2 chiều\n");
        printf("3. Nhập & in List (nhập 1 dòng)\n");
        printf("4. Nhập & in Hàng đợi (Queue)\n");
        printf("0. Thoát\n");

        int choice = 0;
        if (!if_read_int("Chọn dạng dữ liệu (0..4): ", 0, 4, &choice) || choice == 0) {
            printf("Tạm biệt!\n");
            break;
        }

        if (choice == 1) {
            Array1D arr = if_read_array_1d();
            printf("Kết quả: ");
            if_print_array_1d(&arr);
            if_free_array_1d(&arr);
        } else if (choice == 2) {
            Array2D mat = if_read_array_2d();
            if_print_array_2d(&mat);
            if_free_array_2d(&mat);
        } else if (choice == 3) {
            LinkedList list = if_read_list();
            if_print_list(&list);
            if_free_list(&list);
        } else if (choice == 4) {
            Queue q = if_read_queue();
            if_print_queue(&q);
            if_free_queue(&q);
        }
    }

    return 0;
}
