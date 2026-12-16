from input_framework import (
    print_array_1d,
    print_array_2d,
    print_list,
    print_queue,
    read_array_1d,
    read_array_2d,
    read_int_range,
    read_list,
    read_queue,
    setup_utf8,
)


def main() -> None:
    setup_utf8()
    print("==================================================")
    print("    DEMO KHUNG NHẬP DỮ LIỆU TÁI SỬ DỤNG (Python)")
    print("==================================================")

    while True:
        print("\n1. Nhập & in Mảng 1 chiều")
        print("2. Nhập & in Mảng 2 chiều")
        print("3. Nhập & in List")
        print("4. Nhập & in Hàng đợi (Queue)")
        print("0. Thoát")

        choice = read_int_range("Chọn dạng dữ liệu (0..4): ", 0, 4)
        if choice is None or choice == 0:
            print("Tạm biệt!")
            break

        if choice == 1:
            arr = read_array_1d(int)
            print("Kết quả: ", end="")
            print_array_1d(arr)
        elif choice == 2:
            mat = read_array_2d(int)
            print_array_2d(mat)
        elif choice == 3:
            lst = read_list(int)
            print_list(lst)
        elif choice == 4:
            q = read_queue(int)
            print_queue(q)


if __name__ == "__main__":
    main()
