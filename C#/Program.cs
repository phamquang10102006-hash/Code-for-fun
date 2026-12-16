using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Numerics;
using System.Text;

namespace PascalTriangleApp;

internal sealed class PascalTriangle
{
    private readonly int _n;
    private readonly BigInteger[][] _rows;
    private readonly BigInteger _maxVal;

    public PascalTriangle(int n)
    {
        _n = n;
        _rows = new BigInteger[n][];
        _maxVal = BigInteger.One;

        for (int i = 0; i < n; i++)
        {
            _rows[i] = new BigInteger[i + 1];
            _rows[i][0] = BigInteger.One;
            _rows[i][i] = BigInteger.One;

            for (int j = 1; j < i; j++)
            {
                BigInteger val = _rows[i - 1][j - 1] + _rows[i - 1][j];
                _rows[i][j] = val;
                if (val > _maxVal)
                {
                    _maxVal = val;
                }
            }
        }
    }

    public int Height => _n;

    private static double TicksToNanoseconds(long ticks)
    {
        return (double)ticks * 1_000_000_000.0 / Stopwatch.Frequency;
    }

    public static void PrintComplexityAndTime(string timeComp, string spaceComp, double elapsedNs)
    {
        double elapsedMs = elapsedNs / 1_000_000.0;
        double elapsedUs = elapsedNs / 1_000.0;
        Console.WriteLine("--------------------------------------------------");
        Console.WriteLine($"Độ phức tạp thời gian : {timeComp}");
        Console.WriteLine($"Độ phức tạp không gian: {spaceComp}");
        Console.WriteLine($"Thời gian chạy        : {elapsedMs:F4} ms ({elapsedUs:F2} us)");
        Console.WriteLine("--------------------------------------------------");
    }

    public double Feature1Print(bool showStats = true)
    {
        Console.WriteLine($"\n[1] TAM GIÁC PASCAL ({_n} hàng):\n");
        long start = Stopwatch.GetTimestamp();

        int maxDigits = _maxVal.ToString().Length;
        int slot = ((maxDigits + 1) % 2 == 0) ? (maxDigits + 1) : (maxDigits + 2);
        int step = slot / 2;

        var sb = new StringBuilder(_n * _n * slot);
        for (int i = 0; i < _n; i++)
        {
            sb.Append(' ', (_n - 1 - i) * step);
            for (int j = 0; j <= i; j++)
            {
                string numStr = _rows[i][j].ToString();
                int leftPad = (slot - numStr.Length) / 2;
                int rightPad = slot - numStr.Length - leftPad;
                sb.Append(' ', leftPad);
                sb.Append(numStr);
                sb.Append(' ', rightPad);
            }
            sb.AppendLine();
        }
        Console.Write(sb.ToString());

        double elapsedNs = TicksToNanoseconds(Stopwatch.GetTimestamp() - start);
        if (showStats)
        {
            Console.WriteLine();
            PrintComplexityAndTime("O(n^2)", "O(n^2) (lưu tam giác & đệm chuỗi in)", elapsedNs);
        }
        return elapsedNs;
    }

    public double Feature2RowSum(int k, bool showStats = true)
    {
        long start = Stopwatch.GetTimestamp();
        BigInteger sum = BigInteger.Zero;
        BigInteger[] row = _rows[k - 1];
        for (int j = 0; j < row.Length; j++)
        {
            sum += row[j];
        }
        double elapsedNs = TicksToNanoseconds(Stopwatch.GetTimestamp() - start);

        Console.WriteLine($"\n[2] Tổng các phần tử tại hàng {k} (hàng 1 là đỉnh [1]) = {sum}");
        if (showStats)
        {
            PrintComplexityAndTime("O(k) (tối đa O(n))", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsedNs);
        }
        return elapsedNs;
    }

    public double Feature3CountValue(BigInteger targetL, bool showStats = true)
    {
        long start = Stopwatch.GetTimestamp();
        long count = 0;
        for (int i = 0; i < _n; i++)
        {
            for (int j = 0; j <= i; j++)
            {
                if (_rows[i][j] == targetL)
                {
                    count++;
                }
            }
        }
        double elapsedNs = TicksToNanoseconds(Stopwatch.GetTimestamp() - start);

        Console.WriteLine($"\n[3] Số lần xuất hiện của số {targetL} trong tam giác = {count}");
        if (showStats)
        {
            PrintComplexityAndTime("O(n^2)", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsedNs);
        }
        return elapsedNs;
    }

    public double Feature4Fibonacci(bool showStats = true)
    {
        long start = Stopwatch.GetTimestamp();

        var fibs = new List<BigInteger>();
        if (_maxVal >= BigInteger.One)
        {
            fibs.Add(BigInteger.One);
        }
        BigInteger a = 1;
        BigInteger b = 2;
        while (b <= _maxVal)
        {
            fibs.Add(b);
            BigInteger next = a + b;
            a = b;
            b = next;
        }

        var found = new bool[fibs.Count];
        for (int i = 0; i < _n; i++)
        {
            for (int j = 0; j <= i / 2; j++)
            {
                int idx = fibs.BinarySearch(_rows[i][j]);
                if (idx >= 0)
                {
                    found[idx] = true;
                }
            }
        }

        double elapsedNs = TicksToNanoseconds(Stopwatch.GetTimestamp() - start);

        var result = new List<string>();
        for (int i = 0; i < fibs.Count; i++)
        {
            if (found[i])
            {
                result.Add(fibs[i].ToString());
            }
        }

        Console.WriteLine("\n[4] Dãy số Fibonacci đang có trong tam giác Pascal:");
        Console.WriteLine($"    {string.Join(", ", result)}  (Tổng cộng: {result.Count} số)");
        if (showStats)
        {
            PrintComplexityAndTime("O(n^2 * log(n))", "O(n) phụ trợ (O(n^2) lưu tam giác)", elapsedNs);
        }
        return elapsedNs;
    }

    public double Feature5TotalSum(bool showStats = true)
    {
        long start = Stopwatch.GetTimestamp();
        BigInteger total = BigInteger.Zero;
        for (int i = 0; i < _n; i++)
        {
            for (int j = 0; j <= i; j++)
            {
                total += _rows[i][j];
            }
        }
        double elapsedNs = TicksToNanoseconds(Stopwatch.GetTimestamp() - start);

        Console.WriteLine($"\n[5] Tổng tất cả các phần tử trong tam giác Pascal = {total}");
        if (showStats)
        {
            PrintComplexityAndTime("O(n^2)", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsedNs);
        }
        return elapsedNs;
    }

    public double Feature6DistinctCount(bool showStats = true)
    {
        long start = Stopwatch.GetTimestamp();
        var uniqueVals = new HashSet<BigInteger>();
        for (int i = 0; i < _n; i++)
        {
            for (int j = 0; j <= i / 2; j++)
            {
                uniqueVals.Add(_rows[i][j]);
            }
        }
        int distinct = uniqueVals.Count;
        double elapsedNs = TicksToNanoseconds(Stopwatch.GetTimestamp() - start);

        Console.WriteLine($"\n[6] Số lượng số khác nhau tồn tại trong tam giác = {distinct}");
        if (showStats)
        {
            PrintComplexityAndTime("O(n^2) trung bình", "O(n^2) phụ trợ", elapsedNs);
        }
        return elapsedNs;
    }

    public void Feature7RunAll(Func<string, int, int, int?> readInt, Func<string, BigInteger?> readBigInt)
    {
        int? k = readInt($"Nhập chỉ số hàng k cho chức năng 2 (1..{_n}): ", 1, _n);
        if (k is null) return;
        BigInteger? targetL = readBigInt("Nhập số L cần đếm cho chức năng 3: ");
        if (targetL is null) return;

        Console.WriteLine("\n=== THỰC HIỆN TOÀN BỘ TỪ 1 TỚI 6 ===");
        double totalNs = 0;
        totalNs += Feature1Print(false);
        totalNs += Feature2RowSum(k.Value, false);
        totalNs += Feature3CountValue(targetL.Value, false);
        totalNs += Feature4Fibonacci(false);
        totalNs += Feature5TotalSum(false);
        totalNs += Feature6DistinctCount(false);

        Console.WriteLine("\n[7] TỔNG KẾT TOÀN BỘ (1 -> 6):");
        PrintComplexityAndTime("O(n^2 * log(n))", "O(n^2)", totalNs);
    }
}

internal static class Program
{
    private static int? ReadIntRange(string prompt, int minVal, int maxVal)
    {
        while (true)
        {
            Console.Write(prompt);
            string? line = Console.ReadLine();
            if (line is null)
            {
                return null;
            }
            if (int.TryParse(line.Trim().TrimStart('\uFEFF'), out int val) && val >= minVal && val <= maxVal)
            {
                return val;
            }
            Console.WriteLine($"Giá trị không hợp lệ! Vui lòng nhập số nguyên trong khoảng [{minVal}, {maxVal}].");
        }
    }

    private static BigInteger? ReadBigIntNonNeg(string prompt)
    {
        while (true)
        {
            Console.Write(prompt);
            string? line = Console.ReadLine();
            if (line is null)
            {
                return null;
            }
            if (BigInteger.TryParse(line.Trim().TrimStart('\uFEFF'), out BigInteger val) && val >= 0)
            {
                return val;
            }
            Console.WriteLine("Vui lòng nhập một số nguyên không âm hợp lệ!");
        }
    }

    private static void Main()
    {
        Console.OutputEncoding = Encoding.UTF8;
        Console.InputEncoding = Encoding.UTF8;

        Console.WriteLine("==================================================");
        Console.WriteLine("       CHƯƠNG TRÌNH TAM GIÁC PASCAL (C#)");
        Console.WriteLine("==================================================");

        while (true)
        {
            int? nOpt = ReadIntRange("\nNhập số hàng (chiều cao, số tầng) tam giác Pascal (>= 1, nhập 0 để thoát): ", 0, 5000);
            if (nOpt is null || nOpt.Value == 0)
            {
                Console.WriteLine("Tạm biệt!");
                break;
            }
            int n = nOpt.Value;

            long buildStart = Stopwatch.GetTimestamp();
            var pt = new PascalTriangle(n);
            double buildMs = (double)(Stopwatch.GetTimestamp() - buildStart) * 1000.0 / Stopwatch.Frequency;
            Console.WriteLine($"Đã khởi tạo tam giác Pascal {n} tầng (Thời gian tạo: {buildMs:F4} ms, Độ phức tạp: O(n^2)).");

            bool back = false;
            while (!back)
            {
                Console.WriteLine($"\n--- MENU CHỨC NĂNG (n = {n}) ---");
                Console.WriteLine("1. In ra tam giác Pascal đúng hình tam giác");
                Console.WriteLine("2. Tính tổng tại 1 hàng k");
                Console.WriteLine("3. Đếm số lần xuất hiện của 1 số L");
                Console.WriteLine("4. In ra dãy số Fibonacci đang có trong tam giác");
                Console.WriteLine("5. Tính tổng của tam giác này");
                Console.WriteLine("6. Số lượng số khác nhau tồn tại trong tam giác");
                Console.WriteLine("7. Thực hiện toàn bộ từ 1 tới 6");
                Console.WriteLine("0. Quay lại (nhập lại số hàng / thoát)");

                int? choice = ReadIntRange("Chọn chức năng (0..7): ", 0, 7);
                if (choice is null)
                {
                    return;
                }

                switch (choice.Value)
                {
                    case 1:
                        pt.Feature1Print();
                        break;
                    case 2:
                    {
                        int? k = ReadIntRange($"Nhập chỉ số hàng k (1..{n}, hàng 1 là đỉnh [1]): ", 1, n);
                        if (k is not null)
                        {
                            pt.Feature2RowSum(k.Value);
                        }
                        break;
                    }
                    case 3:
                    {
                        BigInteger? targetL = ReadBigIntNonNeg("Nhập số L cần đếm: ");
                        if (targetL is not null)
                        {
                            pt.Feature3CountValue(targetL.Value);
                        }
                        break;
                    }
                    case 4:
                        pt.Feature4Fibonacci();
                        break;
                    case 5:
                        pt.Feature5TotalSum();
                        break;
                    case 6:
                        pt.Feature6DistinctCount();
                        break;
                    case 7:
                        pt.Feature7RunAll(ReadIntRange, ReadBigIntNonNeg);
                        break;
                    case 0:
                        back = true;
                        break;
                }
            }
        }
    }
}
