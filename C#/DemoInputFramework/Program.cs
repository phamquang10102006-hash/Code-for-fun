using System;
using InputFramework;

InputHelper.SetupUtf8();

Console.WriteLine("==================================================");
Console.WriteLine("     DEMO KHUNG NHẬP DỮ LIỆU TÁI SỬ DỤNG (C#)");
Console.WriteLine("==================================================");

while (true)
{
    Console.WriteLine("\n1. Nhập & in Mảng 1 chiều (T[])");
    Console.WriteLine("2. Nhập & in Mảng 2 chiều (T[,])");
    Console.WriteLine("3. Nhập & in List (List<T>)");
    Console.WriteLine("4. Nhập & in Hàng đợi (Queue<T>)");
    Console.WriteLine("0. Thoát");

    int? choice = InputHelper.ReadIntRange("Chọn dạng dữ liệu (0..4): ", 0, 4);
    if (choice is null || choice.Value == 0)
    {
        Console.WriteLine("Tạm biệt!");
        break;
    }

    switch (choice.Value)
    {
        case 1:
        {
            long[] arr = InputHelper.ReadArray1D<long>();
            Console.Write("Kết quả: ");
            InputHelper.PrintArray1D(arr);
            break;
        }
        case 2:
        {
            long[,] mat = InputHelper.ReadArray2D<long>();
            InputHelper.PrintArray2D(mat);
            break;
        }
        case 3:
        {
            var list = InputHelper.ReadList<long>();
            InputHelper.PrintList(list);
            break;
        }
        case 4:
        {
            var q = InputHelper.ReadQueue<long>();
            InputHelper.PrintQueue(q);
            break;
        }
    }
}
