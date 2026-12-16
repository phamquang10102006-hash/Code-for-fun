using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace InputFramework;

public static class InputHelper
{
    public static void SetupUtf8()
    {
        Console.OutputEncoding = Encoding.UTF8;
        Console.InputEncoding = Encoding.UTF8;
    }

    public static string TrimBomAndSpaces(string? s)
    {
        if (string.IsNullOrEmpty(s))
        {
            return string.Empty;
        }
        return s.Trim().TrimStart('\uFEFF').Trim();
    }

    public static int? ReadIntRange(string prompt, int minVal, int maxVal)
    {
        while (true)
        {
            if (!string.IsNullOrEmpty(prompt))
            {
                Console.Write(prompt);
            }
            string? line = Console.ReadLine();
            if (line is null)
            {
                return null;
            }
            string cleaned = TrimBomAndSpaces(line);
            if (int.TryParse(cleaned, NumberStyles.Integer, CultureInfo.InvariantCulture, out int val) &&
                val >= minVal && val <= maxVal)
            {
                return val;
            }
            Console.WriteLine($"Giá trị không hợp lệ! Vui lòng nhập số nguyên trong [{minVal}, {maxVal}].");
        }
    }

    private static bool TryParseGeneric<T>(string token, out T value) where T : IParsable<T>
    {
        return T.TryParse(token, CultureInfo.InvariantCulture, out value!);
    }

    private static List<T>? ReadNTokens<T>(string prompt, int count) where T : IParsable<T>
    {
        var result = new List<T>(count);
        if (count == 0)
        {
            return result;
        }
        if (!string.IsNullOrEmpty(prompt))
        {
            Console.Write(prompt);
        }

        while (result.Count < count)
        {
            string? line = Console.ReadLine();
            if (line is null)
            {
                return null;
            }
            string cleaned = TrimBomAndSpaces(line);
            if (cleaned.Length == 0)
            {
                continue;
            }
            string[] tokens = cleaned.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
            foreach (string tok in tokens)
            {
                if (result.Count >= count)
                {
                    break;
                }
                if (!TryParseGeneric<T>(tok, out T val))
                {
                    Console.WriteLine($"Token '{tok}' không hợp lệ! Vui lòng nhập lại {count - result.Count} phần tử còn lại:");
                    break;
                }
                result.Add(val);
            }
        }
        return result;
    }

    private static List<T>? ReadLineTokens<T>(string prompt) where T : IParsable<T>
    {
        while (true)
        {
            if (!string.IsNullOrEmpty(prompt))
            {
                Console.Write(prompt);
            }
            string? line = Console.ReadLine();
            if (line is null)
            {
                return null;
            }
            string cleaned = TrimBomAndSpaces(line);
            var result = new List<T>();
            if (cleaned.Length == 0)
            {
                return result;
            }
            string[] tokens = cleaned.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
            bool ok = true;
            foreach (string tok in tokens)
            {
                if (!TryParseGeneric<T>(tok, out T val))
                {
                    Console.WriteLine($"Token '{tok}' không hợp lệ! Vui lòng nhập lại cả dòng.");
                    ok = false;
                    break;
                }
                result.Add(val);
            }
            if (ok)
            {
                return result;
            }
        }
    }

    /* ==================== 1. MẢNG 1 CHIỀU ==================== */
    public static T[] ReadArray1D<T>() where T : IParsable<T>
    {
        int? n = ReadIntRange("Nhập số phần tử mảng 1 chiều (n >= 0): ", 0, 1_000_000);
        if (n is null || n.Value == 0)
        {
            return Array.Empty<T>();
        }
        var list = ReadNTokens<T>($"Nhập {n.Value} phần tử (cách nhau bởi dấu cách hoặc xuống dòng): ", n.Value);
        return list is null ? Array.Empty<T>() : list.ToArray();
    }

    public static void PrintArray1D<T>(T[] arr)
    {
        if (arr.Length == 0)
        {
            Console.WriteLine("[] (Mảng rỗng)");
            return;
        }
        Console.WriteLine($"[{string.Join(", ", arr)}] (size = {arr.Length})");
    }

    /* ==================== 2. MẢNG 2 CHIỀU ==================== */
    public static T[,] ReadArray2D<T>() where T : IParsable<T>
    {
        int? r = ReadIntRange("Nhập số hàng (rows >= 1): ", 1, 10_000);
        if (r is null) return new T[0, 0];
        int? c = ReadIntRange("Nhập số cột (cols >= 1): ", 1, 10_000);
        if (c is null) return new T[0, 0];

        var mat = new T[r.Value, c.Value];
        for (int i = 0; i < r.Value; i++)
        {
            var row = ReadNTokens<T>($"Nhập hàng {i + 1} ({c.Value} phần tử): ", c.Value);
            if (row is null)
            {
                return new T[0, 0];
            }
            for (int j = 0; j < c.Value; j++)
            {
                mat[i, j] = row[j];
            }
        }
        return mat;
    }

    public static void PrintArray2D<T>(T[,] mat)
    {
        int rows = mat.GetLength(0);
        int cols = mat.GetLength(1);
        if (rows == 0 || cols == 0)
        {
            Console.WriteLine("[] (Mảng 2 chiều rỗng)");
            return;
        }
        Console.WriteLine($"Mảng 2 chiều ({rows} x {cols}):");
        for (int i = 0; i < rows; i++)
        {
            Console.Write("  ");
            for (int j = 0; j < cols; j++)
            {
                Console.Write($"{mat[i, j],6} ");
            }
            Console.WriteLine();
        }
    }

    /* ==================== 3. LIST (List<T>) ==================== */
    public static List<T> ReadList<T>() where T : IParsable<T>
    {
        return ReadLineTokens<T>("Nhập các phần tử của List (cách nhau bởi dấu cách, Enter trống = rỗng): ")
            ?? new List<T>();
    }

    public static List<T> ReadListN<T>() where T : IParsable<T>
    {
        int? n = ReadIntRange("Nhập số phần tử của List (n >= 0): ", 0, 1_000_000);
        if (n is null || n.Value == 0)
        {
            return new List<T>();
        }
        return ReadNTokens<T>($"Nhập {n.Value} phần tử cho List: ", n.Value) ?? new List<T>();
    }

    public static void PrintList<T>(List<T> list)
    {
        if (list.Count == 0)
        {
            Console.WriteLine("List: [] (rỗng)");
            return;
        }
        Console.WriteLine($"List (size = {list.Count}): {string.Join(" -> ", list)} -> NULL");
    }

    /* ==================== 4. HÀNG ĐỢI (Queue<T>) ==================== */
    public static Queue<T> ReadQueue<T>() where T : IParsable<T>
    {
        var items = ReadLineTokens<T>("Nhập các phần tử Hàng đợi từ đầu đến cuối (cách nhau bởi dấu cách, Enter trống = rỗng): ");
        return items is null ? new Queue<T>() : new Queue<T>(items);
    }

    public static Queue<T> ReadQueueN<T>() where T : IParsable<T>
    {
        int? n = ReadIntRange("Nhập số phần tử Hàng đợi (n >= 0): ", 0, 1_000_000);
        if (n is null || n.Value == 0)
        {
            return new Queue<T>();
        }
        var items = ReadNTokens<T>($"Nhập {n.Value} phần tử cho Hàng đợi: ", n.Value);
        return items is null ? new Queue<T>() : new Queue<T>(items);
    }

    public static void PrintQueue<T>(Queue<T> queue)
    {
        if (queue.Count == 0)
        {
            Console.WriteLine("Queue: [] (rỗng)");
            return;
        }
        Console.WriteLine($"Queue (size = {queue.Count}, front -> rear): [{string.Join(" | ", queue)}]");
    }
}
