#include <stdio.h>
#include <stdlib.h>
#define Size 6

typedef struct List{
    int * head;
    int length;
    int size;
}list;

//初始化顺序表
list initList()
{
    list t;
    t.head=(int*)malloc(Size*sizeof(int));
    if (!t.head)
    {
        printf("初始化失败");
        exit(0);
    }
    t.length=0;
    t.size=Size;
    return t;
}

//在位置 add 处插入新元素 elem（位置从1开始计数）
list insertList(list t,int add,int elem)
{
    // 检查插入位置是否合法
    if (add < 1 || add > t.length + 1)
    {
        printf("插入位置异常！插入失败。\n");
        return t;
    }
    // 如果表满了，需要扩容
    if (t.length >= t.size)
    {
        int *newHead = (int*)realloc(t.head, (t.size + Size) * sizeof(int));
        if (!newHead)
        {
            printf("内存分配失败，插入失败！\n");
            return t;
        }
        t.head = newHead;
        t.size += Size;
    }
    // 从最后一个元素开始向后移动，为新元素腾出位置
    for (int i = t.length - 1; i >= add - 1; i--)
    {
        t.head[i + 1] = t.head[i];
    }
    // 插入新元素
    t.head[add - 1] = elem;
    t.length++;
    printf("插入成功！\n");
    return t;
}

//删除表中第 add 个元素（位置从1开始计数）
list delList(list t,int add)
{
    // 检查删除位置是否合法
    if (add < 1 || add > t.length)
    {
        printf("删除位置异常！删除失败。\n");
        return t;
    }
    // 被删除的元素
    int delElem = t.head[add - 1];
    // 从第add个位置开始，后面的元素向前移动
    for (int i = add; i < t.length; i++)
    {
        t.head[i - 1] = t.head[i];
    }
    t.length--;
    printf("删除成功！被删除的元素是：%d\n", delElem);
    return t;
}

//查找表中数据元素 elem，返回位置（从1开始计数），找不到返回-1
int searchList(list t,int elem)
{
    for (int i = 0; i < t.length; i++)
    {
        if (t.head[i] == elem)
        {
            return i + 1;  // 返回位置（从1开始）
        }
    }
    printf("查找异常！元素 %d 不存在于表中。\n", elem);
    return -1;
}

//输出顺序表
void displayList(list t)
{
    int i;
    for ( i=0;i<t.length;i++)
    {
        printf("%d ", t.head[i]);
    }
    printf("\n");
}

int main()
{
    list t1;
    int i;
    printf("班级：电信 xxx; 姓名：张三丰; 学号：666.\n");
    t1=initList();
    for (i=0; i<Size; i++)
    {
        t1.head[i]=6*i;
        t1.length++;
    }
    printf("新建顺序表：\n");
    displayList(t1);
    
    printf("在第 2 个位置插入元素 2:\n");
    t1=insertList(t1, 2, 2);
    displayList(t1);
    
    printf("删除表中第 1 个元素:\n");
    t1=delList(t1, 1);
    displayList(t1);
    
    printf("元素 6 在表中的位置为:\n");
    int add=searchList(t1, 6);
    if (add != -1)
    {
        printf("%d\n",add);
    }
    
    free(t1.head);
    system("pause");
    return 0;
}
