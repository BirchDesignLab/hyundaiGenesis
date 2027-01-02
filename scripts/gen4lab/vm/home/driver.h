/* Only selections cross a cold boot. No device identifiers, song metadata,
 * active sources or vehicle state. Keep this in sync with preferences.py. */
enum { RECORD_SIZE = 12 };
enum Band { NONE, FM, AM, AUX, BT, USB };
struct Station { int band, value; };
struct Driver {
    int finish, digital, carplay;
    struct Station favorites[6];
};

struct Edit {
    int open, selected;
    struct Station slots[6];
};
static void move_favorite(struct Edit *draft, int slot) {
    if(!draft->selected) {
        if(draft->slots[slot].value) draft->selected=slot+1;
        return;
    }
    int from=draft->selected-1;
    struct Station other=draft->slots[slot];
    draft->slots[slot]=draft->slots[from];
    draft->slots[from]=other;
    draft->selected=0;
}
static int decode_driver(struct Driver *result, const unsigned char *data) {
    if(data[0]!='B' || data[1]!='H' || data[2]!=1 || data[3]>1 || data[4]>1 || data[5]>1)
        return 0;
    struct Driver next={data[3], data[4], data[5], {{0,0}}};
    for(int i=0;i<6;i++) {
        int n=data[6+i];
        if(n==0) continue;
        if(n<=103) next.favorites[i]=(struct Station){FM,875+2*(n-1)};
        else if(n>=128 && n<=246) next.favorites[i]=(struct Station){AM,530+10*(n-128)};
        else return 0;
    }
    *result=next;
    return 1;
}
static int encode_driver(const struct Driver *p, unsigned char *out) {
    if((unsigned)p->finish>1) return 0;
    out[0]='B'; out[1]='H'; out[2]=1;
    out[3]=p->finish; out[4]=p->digital; out[5]=p->carplay;
    for(int i=0;i<6;i++) {
        int f=p->favorites[i].value;
        switch(p->favorites[i].band) {
            case NONE: out[6+i]=0; break;
            case FM:
                if(f<875 || f>1079 || f%2==0) return 0;
                out[6+i]=1+(f-875)/2;
                break;
            case AM:
                if(f<530 || f>1710 || f%10) return 0;
                out[6+i]=128+(f-530)/10;
                break;
            default: return 0;
        }
    }
    return 1;
}
