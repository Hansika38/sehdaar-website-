#include<bits/stdc++.h>
using namespace std;

int main()
{
    int n=5;
    int arr[n]={1,2,5,10,1};
    int largest=arr[0];
    for(int i=0;i<n;i++)
    {
         if(arr[i]>largest)
         {
            largest=arr[i];
         }
    }
    cout<< largest;
}