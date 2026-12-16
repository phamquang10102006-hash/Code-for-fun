#ifndef INPUT_FRAMEWORK_H
#define INPUT_FRAMEWORK_H

#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#endif

static inline void if_setup_utf8(void) {
#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCP(CP_UTF8);
#endif
}

static inline void if_strip_bom_and_trim(char *s) {
    if ((unsigned char)s[0] == 0xEF &&
        (unsigned char)s[1] == 0xBB &&
        (unsigned char)s[2] == 0xBF) {
        memmove(s, s + 3, strlen(s + 3) + 1);
    }
    size_t len = strlen(s);
    while (len > 0 && (s[len - 1] == '\n' || s[len - 1] == '\r')) {
        s[--len] = '\0';
    }
}

static inline bool if_parse_ll(const char *token, long long *out_val) {
    if (!token || *token == '\0') {
        return false;
    }
    errno = 0;
    char *endptr = NULL;
    long long val = strtoll(token, &endptr, 10);
    if (errno == ERANGE || endptr == token || *endptr != '\0') {
        return false;
    }
    *out_val = val;
    return true;
}

static inline bool if_read_int(const char *prompt, int min_val, int max_val, int *out_val) {
    char buf[256];
    while (true) {
        if (prompt) {
            printf("%s", prompt);
            fflush(stdout);
        }
        if (!fgets(buf, sizeof(buf), stdin)) {
            return false;
        }
        if_strip_bom_and_trim(buf);

        char *p = buf;
        while (*p && isspace((unsigned char)*p)) {
            p++;
        }
        char *end = p + strlen(p);
        while (end > p && isspace((unsigned char)end[-1])) {
            *--end = '\0';
        }

        long long val = 0;
        if (!if_parse_ll(p, &val) || val < min_val || val > max_val) {
            printf("Giá trị không hợp lệ! Vui lòng nhập số nguyên trong [%d, %d].\n", min_val, max_val);
            continue;
        }
        *out_val = (int)val;
        return true;
    }
}

static inline bool if_read_n_tokens(const char *prompt, int count, long long *dest) {
    if (count == 0) {
        return true;
    }
    if (prompt) {
        printf("%s", prompt);
        fflush(stdout);
    }

    char line[4096];
    int idx = 0;
    while (idx < count) {
        if (!fgets(line, sizeof(line), stdin)) {
            return false;
        }
        if_strip_bom_and_trim(line);

        char *p = line;
        bool bad_line = false;
        while (*p) {
            while (*p && isspace((unsigned char)*p)) {
                p++;
            }
            if (*p == '\0') {
                break;
            }
            char *start = p;
            while (*p && !isspace((unsigned char)*p)) {
                p++;
            }
            if (*p != '\0') {
                *p = '\0';
                p++;
            }
            long long val = 0;
            if (!if_parse_ll(start, &val)) {
                printf("Token '%s' không phải số nguyên hợp lệ! Vui lòng nhập lại %d phần tử còn lại:\n",
                       start, count - idx);
                bad_line = true;
                break;
            }
            if (idx < count) {
                dest[idx++] = val;
            }
        }
        if (bad_line) {
            continue;
        }
    }
    return true;
}

static inline bool if_read_line_tokens(const char *prompt, long long **out_arr, int *out_count) {
    char line[4096];
    while (true) {
        if (prompt) {
            printf("%s", prompt);
            fflush(stdout);
        }
        if (!fgets(line, sizeof(line), stdin)) {
            return false;
        }
        if_strip_bom_and_trim(line);

        int cap = 16;
        int cnt = 0;
        long long *arr = (long long *)malloc((size_t)cap * sizeof(long long));
        if (!arr) {
            return false;
        }

        char *p = line;
        bool ok = true;
        while (*p) {
            while (*p && isspace((unsigned char)*p)) {
                p++;
            }
            if (*p == '\0') {
                break;
            }
            char *start = p;
            while (*p && !isspace((unsigned char)*p)) {
                p++;
            }
            if (*p != '\0') {
                *p = '\0';
                p++;
            }
            long long val = 0;
            if (!if_parse_ll(start, &val)) {
                printf("Token '%s' không phải số nguyên hợp lệ! Vui lòng nhập lại cả dòng.\n", start);
                ok = false;
                break;
            }
            if (cnt == cap) {
                cap *= 2;
                long long *tmp = (long long *)realloc(arr, (size_t)cap * sizeof(long long));
                if (!tmp) {
                    free(arr);
                    return false;
                }
                arr = tmp;
            }
            arr[cnt++] = val;
        }

        if (!ok) {
            free(arr);
            continue;
        }

        *out_arr = arr;
        *out_count = cnt;
        return true;
    }
}

/* ==================== 1. MẢNG 1 CHIỀU ==================== */
typedef struct {
    int size;
    long long *data;
} Array1D;

static inline Array1D if_read_array_1d(void) {
    Array1D arr = {0, NULL};
    int n = 0;
    if (!if_read_int("Nhập số phần tử mảng 1 chiều (n >= 0): ", 0, 1000000, &n)) {
        return arr;
    }
    if (n == 0) {
        return arr;
    }
    arr.data = (long long *)malloc((size_t)n * sizeof(long long));
    if (!arr.data) {
        return arr;
    }
    arr.size = n;

    char prompt[128];
    snprintf(prompt, sizeof(prompt), "Nhập %d phần tử (cách nhau bởi dấu cách hoặc xuống dòng): ", n);
    if (!if_read_n_tokens(prompt, n, arr.data)) {
        free(arr.data);
        arr.data = NULL;
        arr.size = 0;
    }
    return arr;
}

static inline void if_print_array_1d(const Array1D *arr) {
    if (!arr || arr->size == 0) {
        printf("[] (Mảng rỗng)\n");
        return;
    }
    printf("[");
    for (int i = 0; i < arr->size; i++) {
        if (i > 0) {
            printf(", ");
        }
        printf("%lld", arr->data[i]);
    }
    printf("] (size = %d)\n", arr->size);
}

static inline void if_free_array_1d(Array1D *arr) {
    if (arr && arr->data) {
        free(arr->data);
        arr->data = NULL;
        arr->size = 0;
    }
}

/* ==================== 2. MẢNG 2 CHIỀU ==================== */
typedef struct {
    int rows;
    int cols;
    long long **data;
} Array2D;

static inline void if_free_array_2d(Array2D *mat) {
    if (!mat || !mat->data) {
        return;
    }
    for (int i = 0; i < mat->rows; i++) {
        free(mat->data[i]);
    }
    free(mat->data);
    mat->data = NULL;
    mat->rows = 0;
    mat->cols = 0;
}

static inline Array2D if_read_array_2d(void) {
    Array2D mat = {0, 0, NULL};
    int r = 0, c = 0;
    if (!if_read_int("Nhập số hàng (rows >= 1): ", 1, 10000, &r)) {
        return mat;
    }
    if (!if_read_int("Nhập số cột (cols >= 1): ", 1, 10000, &c)) {
        return mat;
    }

    mat.data = (long long **)malloc((size_t)r * sizeof(long long *));
    if (!mat.data) {
        return mat;
    }
    mat.rows = r;
    mat.cols = c;

    for (int i = 0; i < r; i++) {
        mat.data[i] = (long long *)malloc((size_t)c * sizeof(long long));
        if (!mat.data[i]) {
            mat.rows = i;
            if_free_array_2d(&mat);
            return mat;
        }
    }

    for (int i = 0; i < r; i++) {
        char prompt[128];
        snprintf(prompt, sizeof(prompt), "Nhập hàng %d (%d phần tử): ", i + 1, c);
        if (!if_read_n_tokens(prompt, c, mat.data[i])) {
            if_free_array_2d(&mat);
            return mat;
        }
    }
    return mat;
}

static inline void if_print_array_2d(const Array2D *mat) {
    if (!mat || !mat->data || mat->rows == 0 || mat->cols == 0) {
        printf("[] (Mảng 2 chiều rỗng)\n");
        return;
    }
    printf("Mảng 2 chiều (%d x %d):\n", mat->rows, mat->cols);
    for (int i = 0; i < mat->rows; i++) {
        printf("  ");
        for (int j = 0; j < mat->cols; j++) {
            printf("%6lld ", mat->data[i][j]);
        }
        printf("\n");
    }
}

/* ==================== 3. LIST (DANH SÁCH LIÊN KẾT) ==================== */
typedef struct ListNode {
    long long value;
    struct ListNode *next;
} ListNode;

typedef struct {
    ListNode *head;
    ListNode *tail;
    int size;
} LinkedList;

static inline void if_list_init(LinkedList *list) {
    list->head = NULL;
    list->tail = NULL;
    list->size = 0;
}

static inline bool if_list_push_back(LinkedList *list, long long value) {
    ListNode *node = (ListNode *)malloc(sizeof(ListNode));
    if (!node) {
        return false;
    }
    node->value = value;
    node->next = NULL;
    if (!list->head) {
        list->head = node;
        list->tail = node;
    } else {
        list->tail->next = node;
        list->tail = node;
    }
    list->size++;
    return true;
}

static inline void if_free_list(LinkedList *list) {
    if (!list) {
        return;
    }
    ListNode *cur = list->head;
    while (cur) {
        ListNode *nxt = cur->next;
        free(cur);
        cur = nxt;
    }
    list->head = NULL;
    list->tail = NULL;
    list->size = 0;
}

static inline LinkedList if_read_list(void) {
    LinkedList list;
    if_list_init(&list);

    long long *arr = NULL;
    int cnt = 0;
    if (!if_read_line_tokens("Nhập các phần tử của List (cách nhau bởi dấu cách, Enter trống = rỗng): ", &arr, &cnt)) {
        return list;
    }
    for (int i = 0; i < cnt; i++) {
        if_list_push_back(&list, arr[i]);
    }
    free(arr);
    return list;
}

static inline LinkedList if_read_list_n(void) {
    LinkedList list;
    if_list_init(&list);

    int n = 0;
    if (!if_read_int("Nhập số phần tử của List (n >= 0): ", 0, 1000000, &n) || n == 0) {
        return list;
    }
    long long *tmp = (long long *)malloc((size_t)n * sizeof(long long));
    if (!tmp) {
        return list;
    }
    char prompt[128];
    snprintf(prompt, sizeof(prompt), "Nhập %d phần tử cho List: ", n);
    if (if_read_n_tokens(prompt, n, tmp)) {
        for (int i = 0; i < n; i++) {
            if_list_push_back(&list, tmp[i]);
        }
    }
    free(tmp);
    return list;
}

static inline void if_print_list(const LinkedList *list) {
    if (!list || list->size == 0) {
        printf("List: [] (rỗng)\n");
        return;
    }
    printf("List (size = %d): ", list->size);
    const ListNode *cur = list->head;
    while (cur) {
        printf("%lld", cur->value);
        if (cur->next) {
            printf(" -> ");
        }
        cur = cur->next;
    }
    printf(" -> NULL\n");
}

/* ==================== 4. HÀNG ĐỢI (QUEUE - FIFO) ==================== */
typedef struct QueueNode {
    long long value;
    struct QueueNode *next;
} QueueNode;

typedef struct {
    QueueNode *front;
    QueueNode *rear;
    int size;
} Queue;

static inline void if_queue_init(Queue *q) {
    q->front = NULL;
    q->rear = NULL;
    q->size = 0;
}

static inline bool if_queue_is_empty(const Queue *q) {
    return q->size == 0;
}

static inline bool if_queue_enqueue(Queue *q, long long value) {
    QueueNode *node = (QueueNode *)malloc(sizeof(QueueNode));
    if (!node) {
        return false;
    }
    node->value = value;
    node->next = NULL;
    if (!q->rear) {
        q->front = node;
        q->rear = node;
    } else {
        q->rear->next = node;
        q->rear = node;
    }
    q->size++;
    return true;
}

static inline bool if_queue_dequeue(Queue *q, long long *out_val) {
    if (!q->front) {
        return false;
    }
    QueueNode *old = q->front;
    if (out_val) {
        *out_val = old->value;
    }
    q->front = old->next;
    if (!q->front) {
        q->rear = NULL;
    }
    free(old);
    q->size--;
    return true;
}

static inline void if_free_queue(Queue *q) {
    if (!q) {
        return;
    }
    long long dummy;
    while (if_queue_dequeue(q, &dummy)) {
    }
}

static inline Queue if_read_queue(void) {
    Queue q;
    if_queue_init(&q);

    long long *arr = NULL;
    int cnt = 0;
    if (!if_read_line_tokens("Nhập các phần tử Hàng đợi từ đầu đến cuối (cách nhau bởi dấu cách, Enter trống = rỗng): ", &arr, &cnt)) {
        return q;
    }
    for (int i = 0; i < cnt; i++) {
        if_queue_enqueue(&q, arr[i]);
    }
    free(arr);
    return q;
}

static inline Queue if_read_queue_n(void) {
    Queue q;
    if_queue_init(&q);

    int n = 0;
    if (!if_read_int("Nhập số phần tử Hàng đợi (n >= 0): ", 0, 1000000, &n) || n == 0) {
        return q;
    }
    long long *tmp = (long long *)malloc((size_t)n * sizeof(long long));
    if (!tmp) {
        return q;
    }
    char prompt[128];
    snprintf(prompt, sizeof(prompt), "Nhập %d phần tử cho Hàng đợi: ", n);
    if (if_read_n_tokens(prompt, n, tmp)) {
        for (int i = 0; i < n; i++) {
            if_queue_enqueue(&q, tmp[i]);
        }
    }
    free(tmp);
    return q;
}

static inline void if_print_queue(const Queue *q) {
    if (!q || q->size == 0) {
        printf("Queue: [] (rỗng)\n");
        return;
    }
    printf("Queue (size = %d, front -> rear): [", q->size);
    const QueueNode *cur = q->front;
    while (cur) {
        printf("%lld", cur->value);
        if (cur->next) {
            printf(" | ");
        }
        cur = cur->next;
    }
    printf("]\n");
}

#endif /* INPUT_FRAMEWORK_H */
