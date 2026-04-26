.code
LOAD counter
loop: ADD #2
STORE counter
BRZERO done
BRANY loop
done: SYSCALL 0
.endcode
.data
counter -6
.enddata
