/* E543 already ships zlib. Inflate into the caller's final buffer and
 * reject short output, excess pixels and bad checksums. */
extern void *gzopen(const char *, const char *);
extern int gzread(void *, void *, unsigned);
extern int gzclose(void *);

static int read_sheet(const char *path,void *pixels,int length) {
    void *file=gzopen(path,"rb");
    if(!file) return 0;
    unsigned char extra;
    int loaded=gzread(file,pixels,length)==length && gzread(file,&extra,1)==0;
    return gzclose(file)==0 && loaded;
}
