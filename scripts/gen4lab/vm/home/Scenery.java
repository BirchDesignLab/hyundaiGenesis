/* Original art for Birch's 800 x 480 screen. Render at build time on a JDK,
 * so the ARM guest never has to generate scenery, noise or reflections. */
import java.awt.*;
import java.awt.geom.*;
import java.awt.image.BufferedImage;
import java.nio.file.Path;
import java.util.Random;
import javax.imageio.ImageIO;
import static java.lang.Math.*;

class Scenery {
    static final int W = 800, H = 480, SHORE = 256, DOCK = 395;
    record Light(String name, int sky, int horizon, int mist, int stone, int trees,
                 int shadow, int lake, int metal, int sunX, int sunY) {}
    static final Light[] LIGHTS = {
        new Light("Forest", 0x183238,0xffdd97,0xf5cc85,0x3c5549,0x123a31,0x061914,0x367267,0xf1cd8e,556,151),
        new Light("Walnut", 0x482e36,0xffbc7a,0xffaa66,0x874635,0x4e2720,0x211414,0xaf6240,0xffc088,494,174),
        new Light("Emerald",0x061729,0x73cdba,0x99e7cf,0x164950,0x073c36,0x041819,0x115e54,0x90e9c5,620,110)
    };

    final Light light;
    final boolean night;
    final Random random;
    final int seed;
    Scenery(int index) {
        light = LIGHTS[index];
        night = index == 2;
        seed = 73 + index*327;
        random = new Random(seed);
    }

    static double unit(double f) { return min(1,max(0,f)); }
    static int mix(int a, int b, double t) {
        if (t <= 0) return a;
        if (t >= 1) return b;
        int f = (int)(256*t), g = 256-f;
        return (((a&0xff00ff)*g+(b&0xff00ff)*f)>>>8 & 0xff00ff)
              | (((a&0x00ff00)*g+(b&0x00ff00)*f)>>>8 & 0x00ff00);
    }
    static int grain(int c, int d) {
        return min(255,max(0,((c>>16)&255)+d))<<16 |
               min(255,max(0,((c>>8)&255)+d))<<8 |
               min(255,max(0,(c&255)+d));
    }
    static double hash(int x, int y) {
        int h = x*0x6c8e9cf5 + y*0x23b893a7;
        h = (h ^ h>>>15)*0x2c1b3c6d;
        h = (h ^ h>>>12)*0x297a2d39;
        return (h ^ h>>>15) / 2147483648.0;
    }
    static double noise(double x, double y) {
        int a = (int)floor(x), b = (int)floor(y);
        double u = x-a, v = y-b;
        u = u*u*(3-2*u);
        v = v*v*(3-2*v);
        return (1-v)*((1-u)*hash(a,b)+u*hash(a+1,b)) + v*((1-u)*hash(a,b+1)+u*hash(a+1,b+1));
    }
    static double detail(double x, double y) {
        return noise(x,y) + .48*noise(2.1*x,2.2*y) + .23*noise(4.5*x,4.7*y)
                          + .13*noise(9.6*x,9.9*y) + .08*noise(18.5*x,21*y);
    }
    static Graphics2D graphics(BufferedImage img) {
        Graphics2D g = img.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_INTERPOLATION, RenderingHints.VALUE_INTERPOLATION_BILINEAR);
        g.setRenderingHint(RenderingHints.KEY_STROKE_CONTROL, RenderingHints.VALUE_STROKE_PURE);
        return g;
    }

    int sky(double x, double y) {
        int c = mix(light.sky, light.horizon, pow(unit(y/214),1.4));
        double d = hypot(x-light.sunX,y-light.sunY);
        if (night) {
            // A folded curtain of light above the mountains.
            double h = 167 - 53*cos(.011*x) + 23*sin(.024*x) + 14*noise(x/39,seed);
            double dy = (y-h)/44;
            double ray = .66+.24*detail(x/10+y*.022,seed+1);
            c = mix(c,0x42ffad, exp(-abs(dy)*(dy<0 ? 1.3 : 5))*ray*.62);
            c = mix(c,0xcee7dc, exp(-d/39)*.65);
        } else {
            double cloud = detail(x/117+seed,y/12+11+.00007*(x-440)*(x-440));
            c = mix(c,light.mist, .18*cloud+.033);
            c = mix(c,light.horizon, .68*exp(-d/136));
            c = mix(c,0xfff5c6, .95*exp(-d/41));
        }
        return mix(c,night ? 0xfff5d7 : 0xfffbd6, (night ? 17 : 23)-d);
    }

    // Draw the branching edge of a tree with separate, tapering boughs.
    void pine(Graphics2D g, double x, double base, double height, int color) {
        double w = height*(.105 + .055*random.nextDouble());
        Path2D p = new Path2D.Double();
        p.moveTo(x-w*.04,base);
        for (int s : new int[]{-1,1}) {
            int count = 5+(int)(height*.27);
            for (int n=0;n<=count;n++) {
                double k = s<0 ? 1.-n/(double)count : n/(double)count;
                double yy = base-height*(1-.92*k);
                double b = s*w*pow(k,.85)*(.46+.7*random.nextDouble());
                p.lineTo(x+b*.39,yy-s*height*.016);
                p.lineTo(x+b,yy+height*(.008+.068*random.nextDouble())*k);
                p.lineTo(x+b*.65,yy+height*.019*k);
            }
            if(s>0) p.lineTo(x+w*.04,base);
        }
        p.closePath();
        g.setColor(new Color(color));
        g.fill(p);
    }

    void ridges(BufferedImage canvas, Graphics2D g) {
        for (int layer=0;layer<7;layer++) {
            double fall = layer/6.;
            double[] top = new double[W*2];
            for(int j=0;j<top.length;j++) {
                double x = j*.5;
                double bank = min(1.4,abs(x-528+48*sin(layer*2.5))/300.);
                double ridge = detail(x/(89+10*layer),seed+layer*3.71);
                double y = 190 + 10*layer - (52-2*layer)*bank;
                if(layer<3) {
                    y += (27-3*layer)*ridge + 3*noise(x/3,seed-layer);
                    y -= 32*exp(-abs(x-(350+layer*190))/40.);
                } else {
                    y += 14*ridge + 19*sin(x/171+layer*3.3);
                }
                top[j] = min(254,y);
            }
            int air = mix(light.mist,light.stone,.36+fall);
            for (int j=0;j<top.length;j++) {
                double x=j*.5, h=top[j];
                double glow = exp(-abs(x-light.sunX)/125.);
                int ink=mix(air,light.trees,fall*.94);
                int forest=mix(ink,light.mist,glow*(.46-.33*fall));
                for(int r=(int)(h*2);r<SHORE*2;r++){
                    double dh = r*.5-h;
                    int c = forest;
                    if(layer<3) {
                        double u = x+dh*.6*signum(x-light.sunX);
                        double face = detail(u/18+layer*110,dh/72);
                        double glint=unit((face-.17)*1.2) * exp(-dh/19);
                        c=mix(c,night ? 0xc5f7ff : 0xfff2cc,glint*(.81-.19*layer));
                    }
                    double fog = .22+.17*detail(x/115,seed+layer+r*.016);
                    canvas.setRGB(j,r,mix(c,light.mist,unit(dh/42)*fog*(1-.47*fall)));
                }
                if (layer>=3 && random.nextDouble()<.48)
                    pine(g,x,h+1, (1+random.nextDouble()*2)*(layer-2)*(.54+.58*fall),forest);
            }
        }
    }

    void lake(BufferedImage image) {
        int glint = night ? 0xc2fdec : 0xffefa9;
        for(int i=0;i<W*2;i++) {
            double x=i*.5;
            for (int j=SHORE*2;j<DOCK*2;j++) {
                double h=j*.5-SHORE, u=unit(h/134);
                double wave=noise(x/(5+u*34),j*.63)+.42*noise(x/(2+u*7),j*1.34);
                int r=(int)(2*(SHORE-1-h*.95+wave*(1+12*u)));
                int c=image.getRGB(i,min(2*SHORE-1,max(0,r)));
                int tint=mix(light.mist,light.lake,unit(h/58+.15*wave));
                c=mix(c,tint,.37+.18*wave);
                double d=abs(x-light.sunX+wave*(4+u*31));
                c=mix(c,glint,exp(-d/(13+u*39))*(.56+.84*wave));
                image.setRGB(i,j,c);
            }
        }
    }

    void shore(Graphics2D g, boolean left, int layer, double extent, int bottom, int color) {
        for(double t=0;t<=extent;t+=.5) {
            double x=left?t:W-t;
            double v=1-t/extent;
            double h=pow(v,.76)*(100+27*layer+47*detail(x/145,seed+layer+8)) + random.nextDouble()*1.2;
            double edge=bottom-8*t/extent;
            g.setColor(new Color(color));
            g.fill(new Rectangle2D.Double(x,edge-h,1,h*1.06+2));
            if(random.nextDouble() < .44) {
                double tree=(2+pow(v,.9)*(18+15*layer))*(.3+random.nextDouble());
                pine(g,x,edge-h+2,tree,grain(color,(int)(random.nextDouble()*6)));
            }
        }
    }
    BufferedImage landscape() {
        BufferedImage hi = new BufferedImage(W*2,H*2,BufferedImage.TYPE_INT_RGB);
        Graphics2D g = graphics(hi);
        g.scale(2,2);
        for(int y=0;y<SHORE*2;y++)
            for(int x=0;x<W*2;x++) hi.setRGB(x,y,sky(x*.5,y*.5));
        if (night) for(int i=0;i<250;i++) {
            g.setColor(new Color(1f,1f,1f,random.nextFloat()*.8f));
            double r=.34+random.nextDouble()*1.24;
            g.fill(new Ellipse2D.Double(random.nextDouble()*W,random.nextDouble()*155,r,r));
        }
        ridges(hi,g);
        lake(hi);
        shore(g,true,0,433,284,mix(light.trees,light.mist,.065));
        shore(g,false,0,180,269,light.trees);
        shore(g,true,1,366,315,mix(light.trees,light.shadow,.32));
        shore(g,false,1,151,304,mix(light.trees,light.shadow,.66));
        shore(g,true,2,304,388,light.shadow);
        shore(g,false,2,79,372,light.shadow);
        for(int n=0;n<83;n++) {
            double x=random.nextDouble()*388;
            pine(g,x,419,(111+random.nextDouble()*296)*pow(1-x/395,.53),light.shadow);
        }
        for(int n=0;n<21;n++) {
            double x=random.nextDouble()*96;
            pine(g,W-x,413,(100+random.nextDouble()*310)*(1-x/110),light.shadow);
        }
        g.dispose();
        BufferedImage img = new BufferedImage(W,H,BufferedImage.TYPE_INT_RGB);
        g=graphics(img);
        g.drawImage(hi,0,0,W,H,null);
        g.dispose();
        for(int y=0;y<H;y++) for(int x=0;x<W;x++) {
            int c=img.getRGB(x,y);
            c=mix(c,light.shadow,.85*pow(unit(1-y/113.),1.2));
            c=mix(c,light.shadow,.52*pow(unit(1-x/382.),1.2));
            c=mix(c,light.shadow,.96*pow(unit((y-255.)/138.),.82));
            if(y>=DOCK) {
                double t=(double)(y-DOCK)/(H-DOCK);
                c=mix(light.shadow,0x0a0a0a,.24+.48*t);
                c=grain(c,(int)(12*exp(-t*11)));
                if (y==DOCK) c=mix(c,light.metal,.31+.11*sin(x*.017));
            }
            // Triangular dither before Android's RGB565 quantization.
            int d=(int)round((random.nextDouble()-random.nextDouble())*(y<DOCK ? 5 : 3));
            img.setRGB(x,y,grain(c,d));
        }
        return img;
    }

    static void segment(Graphics2D g, double width, double... xy) {
        g.setStroke(new BasicStroke((float)width,BasicStroke.CAP_ROUND,BasicStroke.JOIN_ROUND));
        Path2D p = new Path2D.Double();
        p.moveTo(xy[0],xy[1]);
        for(int i=2;i<xy.length;i+=2) p.lineTo(xy[i],xy[i+1]);
        g.draw(p);
    }
    static void shape(Graphics2D g, int color, double... xy) {
        Path2D p = new Path2D.Double();
        p.moveTo(xy[0],xy[1]);
        for(int i=2;i<xy.length;i+=2) p.lineTo(xy[i],xy[i+1]);
        p.closePath();
        g.setColor(new Color(color));
        g.fill(p);
    }

    static void wings(Graphics2D g, int gold) {
        for (int d : new int[]{-1,1}) {
            shape(g,gold,d*8,-5,d*15,-8,d*39,-6,d*34,-4,d*16,-5,d*8,-2);
            shape(g,gold,d*8,-.3,d*16,-3.2,d*32,-2.5,d*27,-.6,d*16,-1.1,d*7,2.1);
            shape(g,gold,d*6.5,4,d*17,.8,d*25,1,d*19,3,d*5,6.6);
        }
        g.setColor(new Color(gold));
        segment(g,1.8,-6.5,-5.3,0,-7,6.5,-5.3,5,2,0,8,-5,2,-6.5,-5.3);
        shape(g,gold,-3.7,-3.5,3.7,-3.5,0,3.5);
    }

    // A turned bezel with two opposing highlights and a recessed sunburst dial.
    void clock(BufferedImage img) {
        int gold=light.metal, dark=light.shadow;
        for(int j=0;j<544;j++) for(int i=0;i<544;i++) {
            double x=(i-271.5)*.5,y=(j-271.5)*.5;
            double a=atan2(y,x), r=hypot(x,y);
            if(r>119) {
                int alpha=(int)(138*pow(unit((135.-hypot(x,y-6))/20.),2));
                img.setRGB(i,j,alpha<<24);
                continue;
            }
            double shine=pow(abs(cos(a+.92)),5);
            double ring=sin(r*4.7)*.06 + random.nextDouble()*.04;
            int metal=mix(mix(gold,0x463126,.67),0xfffae9,shine+ring);
            int color;
            if (r>118) color=0x100e0a;
            else if (r>116.3) color=mix(metal,0xffecba,.38);
            else if (r>114.4) color=mix(metal,0x171410,.66);
            else if (r>110) color=metal;
            else if (r>109) color=mix(gold,0xfff5e6,.35);
            else if (r>107) color=dark;
            else {
                double sun=.36+.41*abs(cos(a+1.3))+.13*noise(a*132,seed)+.085*sin(464*a);
                int enamel=mix(light.trees,night?0x30b18a:light.mist,.12);
                color=mix(mix(dark,0x000302,.66),enamel,sun*unit((109-r)/23)*.68);
                if(r<76) color=mix(color,dark,.10+.055*sin(r*3.1));
                if(abs(r-76)<.42 || abs(r-103)<.42) color=mix(color,gold,.35);
            }
            img.setRGB(i,j,0xff000000|grain(color,(int)(random.nextGaussian()*2)));
        }
        Graphics2D g=graphics(img);
        g.scale(2,2);
        g.translate(136,136);
        for (int i=0;i<60;i++) {
            if(i%5==0) {
                for(int s : i==0 ? new int[]{-1,1} : new int[]{0}) {
                    double x=s*3.3;
                    shape(g,0x100d08,x-2,-99,x+3,-99,x+2,-81,x-1,-81);
                    shape(g,gold,x-2.2,-101,x+2.2,-101,x+1.6,-82,x-1.6,-82);
                    shape(g,0xfffae6,x-2.2,-101,x,-100,x,-83,x-1.6,-82);
                }
            } else {
                g.setColor(new Color(mix(gold,0xffffff,.27)));
                segment(g,1.28,0,-100,0,-95);
            }
            g.rotate(PI/30);
        }
        g.translate(0,-38);
        g.scale(.68,.68);
        wings(g,gold);
        g.dispose();
    }

    void phone(Graphics2D g, BufferedImage scene) {
        // The phone and its lead share the landscape of the selected finish.
        g=(Graphics2D)g.create(275,0,330,272);
        g.translate(155,119);
        g.setColor(new Color(light.metal));
        g.setStroke(new BasicStroke(3));
        g.draw(new CubicCurve2D.Double(0,108,0,169,88,115,202,128));
        for(int s: new int[]{-1,1}) {
            g.setColor(new Color(0x9a9483));
            g.fillRoundRect(s*57-1,-49,3,s<0 ? 26 : 39,3,3);
        }
        g.setColor(new Color(light.metal));
        g.fillRoundRect(-6,97,12,23,5,5);
        g.setPaint(new GradientPaint(-57,-107,new Color(0xfffedf),48,-42,new Color(0x877453),true));
        g.fillRoundRect(-57,-110,114,218,35,35);
        g.setColor(new Color(0x080b0c));
        g.fillRoundRect(-54,-107,108,212,31,31);
        Shape bounds=g.getClip();
        g.clip(new RoundRectangle2D.Double(-49,-102,98,202,24,24));
        g.drawImage(scene,-49,-102,49,100,light.sunX-93,0,light.sunX+93,390,null);
        g.setClip(bounds);
        g.fillRoundRect(-17,-97,34,8,9,9);
        g.setColor(Color.WHITE);
        segment(g,2.4,-15,94,15,94);
        g.dispose();
    }
    // One coordinated family of 32-unit outline icons. The press and focus
    // states use the same silhouettes as the labels in the bottom rail.
    static void symbol(Graphics2D g, int i) {
        g.setStroke(new BasicStroke(1.95f,BasicStroke.CAP_ROUND,BasicStroke.JOIN_ROUND));
        switch(i) {
            case 0 -> {
                segment(g,2,-15,-1,0,-14,15,-1);
                segment(g,2,-11,-4,-11,12,-3,12,-3,4,3,4,3,12,11,12,11,-4);
            }
            case 1 -> {
                segment(g,1.9,-14,-9,-5,-13,5,-9,14,-13,14,9,5,13,-5,9,-14,13,-14,-9);
                segment(g,1.7,-5,-12,-5,9);
                segment(g,1.7,5,-9,5,12);
            }
            case 2 -> {
                g.drawRoundRect(-15,-9,30,22,6,6);
                g.drawOval(-11,-4,12,12);
                segment(g,1.8,5,-2,10,-2);
                segment(g,1.8,5,4,10,4);
                segment(g,2,-12,-9,9,-15);
            }
            case 3 -> {
                g.drawRoundRect(-14,-14,28,28,12,12);
                g.draw(new Arc2D.Double(-8,-8,16,16,145,254,Arc2D.OPEN));
                segment(g,1.8,-9,-9,-7,-4,-2,-5);
                segment(g,1.7,0,-3,4,0,0,3,0,-3);
            }
            case 4 -> {
                for (int k=0;k<6;k++) {
                    segment(g,1.8,0,0,0,-15);
                    segment(g,1.8,-4,-12,0,-8,4,-12);
                    g.rotate(PI/3);
                }
            }
            case 5 -> {
                for(int x : new int[]{-12,3}) for(int y : new int[]{-12,3})
                    g.drawRoundRect(x,y,10,10,4,4);
            }
            case 6 -> {
                g.drawOval(3,-13,8,8);
                segment(g,1.8,-17,10,-5,-9,7,10,-17,10);
                segment(g,1.8,2,2,7,-3,16,10,6,10);
                segment(g,1.5,-10,-1,-6,0,-3,-2,1,0);
            }
            case 7 -> {
                int n=0;
                for(int h : new int[]{3,8,13,6,11,4}) {
                    int x=-14+n++*5;
                    segment(g,2.2,x,-h,x,h);
                }
            }
            case 8 -> {
                g.drawOval(-7,-7,14,14);
                for(int k=0;k<8;k++) {
                    segment(g,1.8,0,-11,0,-15);
                    g.rotate(PI/4);
                }
            }
            case 9 -> {
                g.rotate(-PI/4);
                for(int k=0;k<2;k++){
                    g.draw(new Arc2D.Double(-16,-6,12,12,90,180,Arc2D.OPEN));
                    segment(g,2,-10,-6,-3,-6,-1,-5);
                    segment(g,2,-10,6,-3,6,-1,5);
                    g.rotate(PI);
                }
                segment(g,2,-8,0,8,0);
            }
            case 10 -> {
                for (int x : new int[]{-10,0,10}) {
                    int y=x==0 ? -5 : 5;
                    segment(g,1.8,x,-13,x,y-4);
                    g.drawOval(x-3,y-3,6,6);
                    segment(g,1.8,x,y+4,x,13);
                }
            }
            case 11 -> {
                for(int x=-10;x<=10;x+=10) for(int y=-10;y<=10;y+=10)
                    g.fillRoundRect(x-2,y-2,5,5,2,2);
            }
            case 12 -> {
                Path2D leaf=new Path2D.Double();
                leaf.moveTo(-9,9);
                leaf.curveTo(-17,-9,2,-6,12,-14);
                leaf.curveTo(13,1,8,14,-9,9);
                g.draw(leaf);
                segment(g,1.7,-13,14,-5,5,4,-3);
            }
            case 13 -> {
                g.draw(new Arc2D.Double(-11,-12,22,23,124,292,Arc2D.OPEN));
                segment(g,2,0,-14,0,-2);
            }
        }
    }

    // A second instrument sheet. All dimensions below are logical screen
    // pixels. The host supersamples them once, before the guest boots.
    static Graphics2D tile(Graphics2D g, int x, int y, int w, int h) {
        return (Graphics2D)g.create(x,y,w,h);
    }
    static void wash(Graphics2D g, Shape s, int x, int y, int w, int h, int... colors) {
        float[] stops = new float[colors.length];
        Color[] ink = new Color[colors.length];
        for(int i=0;i<colors.length;i++) {
            stops[i]=(float)i/(colors.length-1);
            ink[i]=new Color(colors[i]);
        }
        g.setPaint(new LinearGradientPaint(x,y,x+w,y+h,stops,ink));
        g.fill(s);
    }
    static void shine(Graphics2D g, Shape s, int accent) {
        wash(g,s,-48,-40,96,80,0x63503a,0xfff9e3,accent,0x60554c,0xe8dac0,0x332c26);
    }
    static Ellipse2D disc(double radius) {
        return new Ellipse2D.Double(-radius,-radius,radius*2,radius*2);
    }
    static void paint(Graphics2D g, Shape s, int rgb) {
        g.setColor(new Color(rgb));
        g.fill(s);
    }
    static void halo(Graphics2D g, int accent, int r) {
        g.setPaint(new RadialGradientPaint(0,0,r,new float[]{0,.56f,1},
            new Color[]{new Color(accent|0x7c000000,true),new Color(accent|0x46000000,true),
                        new Color(accent,true)}));
        g.fill(disc(r));
    }
    void record(Graphics2D page, BufferedImage scene) {
        Graphics2D g=tile(page,0,0,304,240);
        g.translate(128,117);
        halo(g,light.metal,117);
        g.translate(1,5);
        paint(g,disc(112),0x010303);
        g.translate(-1,-5);
        shine(g,disc(111),light.metal);
        paint(g,disc(109),0x111619);
        // Two broad windows reflected in the vinyl, with silent lead-in
        // bands between grooves. A cropped lake forms the paper label.
        for(int i=0;i<720;i++) {
            double a=i*PI/360;
            double v=pow(abs(cos(a-.86)),13)*.62+pow(abs(cos(a+.94)),21)*.26;
            int glow=mix(light.metal,0xcbe6ee,.76);
            g.setColor(new Color(mix(0x080a0c,glow,v*.76+.025)));
            g.fill(new Arc2D.Double(-108,-108,216,216,i*.5,.88,Arc2D.PIE));
        }
        for(int k=77;k<=215;k++) {
            g.setStroke(new BasicStroke(.48f));
            boolean quiet=k==111||k==142||k==169||k==188||k>209;
            g.setColor(quiet ? new Color(7,8,10,170) :
                       k%2==0 ? new Color(208,220,233,29) : new Color(0,0,0,83));
            g.draw(disc(k*.5));
        }
        paint(g,disc(39),0x030303);
        paint(g,disc(37),light.metal);
        Shape clip=g.getClip();
        g.clip(disc(36));
        g.drawImage(scene,-37,-37,37,37,345,0,735,390,null);
        g.setClip(clip);
        Graphics2D mark=(Graphics2D)g.create();
        mark.translate(0,19);
        mark.scale(.48,.48);
        wings(mark,light.metal);
        mark.dispose();
        paint(g,disc(5),0x100e0a);
        paint(g,disc(3.5),0xf6ecd6);
        g.translate(136,-73);
        // Counterweight, gimbal, polished tonearm and cartridge
        g.rotate(.27);
        paint(g,new RoundRectangle2D.Double(-12,-36,24,33,5,5),0x101010);
        wash(g,new Rectangle2D.Double(-11,-33,22,22),-11,0,22,0,0x32271b,0xffebc8,0xa68c6d,0x4a4133);
        paint(g,disc(24),0x080909);
        shine(g,disc(21),light.metal);
        paint(g,disc(17),0x212628);
        shine(g,disc(10),light.metal);
        g.setColor(new Color(0,0,0,135));
        segment(g,11,3,3,3,114,-18,148);
        g.setColor(new Color(0x827365));
        segment(g,8,0,0,0,112,-21,146);
        g.setColor(new Color(0xfff8da));
        segment(g,3.2,-1,0,-1,111,-22,146);
        g.translate(-22,146);
        g.rotate(.52);
        wash(g,new RoundRectangle2D.Double(-9,-13,18,30,5,5),-8,0,16,0,
            light.metal,0x483c2e,0x130f0c,0xa29272);
        paint(g,new Rectangle2D.Double(-7,6,14,9),light.metal);
        g.dispose();
    }

    // Upholstery is drawn in layers. The side bolsters cast the darkest
    // shadows. Perforations and twin topstitching follow the insert clips.
    void leather(Graphics2D g, Shape s, int y, int height, boolean quilt) {
        int hide=mix(light.stone,night?0x726657:0xb4713e,night?.38:.71);
        int seam=mix(hide,0x120a08,.68), highlight=mix(hide,0xffdcaf,.41);
        wash(g,s,0,y,0,height,highlight,hide,mix(hide,seam,.32),hide,seam);
        Shape clip=g.getClip();
        g.clip(s);
        for(int j=y;j<y+height;j+=3) for(int i=-82+(j%2);i<82;i+=4) {
            g.setColor(new Color(255,234,208,random.nextInt(23)+5));
            g.fillRect(i,j,2,1);
            if(quilt) {
                g.setColor(new Color(8,5,3,74));
                g.fillOval(i,j,1,1);
            }
        }
        if(quilt) for(int d:new int[]{-1,1}) for(int n=-8;n<=8;n++) {
            g.setColor(new Color(25,12,6,69));
            segment(g,1.35,n*16,y,n*16+d*110,y+122);
            g.setColor(new Color(255,226,182,72));
            segment(g,.74,n*16,y+1,n*16+d*110,y+123);
        }
        g.setClip(clip);
        g.setStroke(new BasicStroke(1.15f));
        g.setColor(new Color(seam));
        g.draw(s);
    }
    void seat(Graphics2D g) {
        int tan=mix(light.stone,night?0x938679:0xd38a52,night?.38:.68);
        int dark=mix(tan,0x130d0b,.8);
        for(int x:new int[]{-18,13})
            wash(g,new Rectangle(x,26,6,22),x,0,6,0,0x443526,0xf6f6eb,0x534332);
        Shape shell=new RoundRectangle2D.Double(-66,40,132,161,52,55);
        paint(g,shell,dark);
        leather(g,new RoundRectangle2D.Double(-58,42,116,140,36,42),42,140,false);
        leather(g,new RoundRectangle2D.Double(-42,74,84,105,21,20),74,105,true);
        leather(g,new RoundRectangle2D.Double(-66,171,132,59,29,22),171,59,false);
        leather(g,new RoundRectangle2D.Double(-47,176,94,46,12,16),176,46,true);
        for (int sign:new int[]{-1,1}) {
            Graphics2D a=(Graphics2D)g.create();
            a.scale(sign,1);
            Path2D side=new Path2D.Double();
            side.moveTo(47,45);
            side.curveTo(67,48,78,71,72,117);
            side.curveTo(70,144,81,173,72,213);
            side.curveTo(67,232,45,233,42,216);
            side.curveTo(52,191,37,166,38,144);
            side.curveTo(38,118,52,85,45,71);
            side.curveTo(42,63,32,51,47,45);
            wash(a,side,38,0,39,3,dark,tan,mix(tan,0xffdcac,.45),tan,dark);
            a.setStroke(new BasicStroke(1f));
            a.setColor(new Color(dark));
            a.draw(side);
            for(int offset:new int[]{0,3}) {
                a.translate(offset,0);
                a.setStroke(new BasicStroke(.85f,1,1,1,new float[]{2,2},0));
                a.setColor(new Color(254,216,166,190));
                a.draw(new CubicCurve2D.Double(49,53,80,91,45,124,57,216));
            }
            a.dispose();
        }
        // Collar, wing embroidery and floating head restraint.
        g.setColor(new Color(10,7,6,92));
        g.fillRoundRect(-37,34,74,19,15,16);
        leather(g,new RoundRectangle2D.Double(-39,6,78,39,21,20),6,39,false);
        g.setColor(new Color(255,240,209,110));
        g.setStroke(new BasicStroke(.8f));
        g.drawRoundRect(-35,9,70,31,14,14);
        Graphics2D emblem=(Graphics2D)g.create();
        emblem.translate(0,62);
        emblem.scale(.52,.52);
        wings(emblem,mix(light.metal,0xfce6cd,.47));
        emblem.dispose();
    }
    void cabin(Graphics2D sheet) {
        Graphics2D c=tile(sheet,304,0,496,240);
        c.translate(248,0);
        // The center stack in dark walnut, with matched burl and chrome rails.
        for(int side:new int[]{-1,1}) {
            Graphics2D g=(Graphics2D)c.create();
            g.translate(side*118,0);
            seat(g);
            g.dispose();
        }
        wash(c,new RoundRectangle2D.Double(-45,128,90,101,14,12),-45,0,90,0,
             0x110f0e,0x615547,0x0f0e0c,0x413b36,0x0c0807);
        for(int x=-37;x<=37;x++) {
            c.setColor(new Color(mix(0x291810,0xa57444,
                .1+.36*detail(x*.04,seed)+.14*sin(x*2.6))));
            c.fillRect(x,134,1,90);
        }
        for(int side:new int[]{-1,1}) {
            c.setColor(new Color(light.metal));
            segment(c,1.6,side*38,135,side*38,221);
            paint(c,new RoundRectangle2D.Double(side*17-15,172,30,23,4,4),0x130e09);
            for(int j=177;j<195;j+=4) {
                c.setColor(new Color(0x776754));
                segment(c,1,side*17-12,j,side*17+12,j);
            }
        }
        leather(c,new RoundRectangle2D.Double(-42,118,84,45,12,13),118,45,false);
        c.dispose();
    }

    // Matched miniatures for the Menu and Apps pages. Reuse actual
    // instrument artwork for the watch, seats, record and phone.
    void miniature(Graphics2D page, BufferedImage scene, BufferedImage trim, BufferedImage atlas, int index) {
        Graphics2D g=tile(page,(index%6)*120,240+index/6*120,120,120);
        g.translate(60,60);
        halo(g,light.metal,60);
        int accent=light.metal;
        switch(index) {
            case 0 -> {
                g.drawImage(trim,-59,-59,59,59,0,0,272,272,null);
                g.setColor(new Color(0xfffbe8));
                segment(g,3,-20,-16,0,0,30,-21);
                paint(g,disc(3),accent);
            }
            case 1 -> {
                shine(g,disc(49),accent);
                paint(g,disc(46),0x100f0d);
                shine(g,disc(44),accent);
                for(int k=0;k<16;k++) {
                    double r=10+k*2.1;
                    int n=(int)(r*2.3);
                    for(int i=0;i<n;i++) {
                        double a=2*PI*i/n+k*.038;
                        paint(g,new Ellipse2D.Double(r*cos(a)-.76,r*sin(a)-.76,1.52,1.52),0x19140f);
                    }
                }
                paint(g,disc(8),0x2b241f);
                shine(g,disc(6),accent);
            }
            case 2 -> {
                shine(g,new RoundRectangle2D.Double(-56,-36,112,72,9,9),accent);
                paint(g,new RoundRectangle2D.Double(-54,-34,108,68,7,7),0x080808);
                g.drawImage(scene,-50,-30,50,30,0,0,W,H,null);
            }
            case 3 -> {
                shine(g,disc(46),accent);
                paint(g,disc(43),light.shadow);
                g.setColor(new Color(accent));
                segment(g,3.6,-14,-16,15,13,0,27,0,-27,15,-13,-14,16);
                for(int k=0;k<2;k++) {
                    g.draw(new Arc2D.Double(-31,-31,62,62,-23,46,Arc2D.OPEN));
                    g.rotate(PI);
                }
            }
            case 4 -> {
                // Fluted control knob, turned top and a single illuminated index.
                shine(g,disc(49),accent);
                paint(g,disc(47),0x11100e);
                for(int j=0;j<84;j++) {
                    g.setColor(new Color(mix(accent,0x121414,.65+.26*cos(j*.15))));
                    segment(g,1.5,0,40,0,46);
                    g.rotate(PI/42);
                }
                shine(g,disc(40),accent);
                wash(g,disc(37),-30,-31,69,62,0x625e58,0x201f20,0x090908);
                g.setColor(new Color(accent));
                segment(g,3,0,-33,0,-25);
                g.scale(.92,.92);
                symbol(g,10);
            }
            case 5 -> {
                for(int k=0;k<4;k++) {
                    Graphics2D h=(Graphics2D)g.create();
                    h.translate(k%2*45-22,k/2*45-22);
                    var s=new RoundRectangle2D.Double(-19,-19,38,38,12,12);
                    wash(h,s,-18,-18,36,36,mix(accent,0xffffff,.75),accent,
                         mix(accent,light.shadow,k*.16+.13));
                    h.setColor(new Color(light.shadow));
                    h.scale(.8,.8);
                    symbol(h,new int[]{2,3,4,1}[k]);
                    h.dispose();
                }
            }
            case 6 -> g.drawImage(atlas,-57,-47,64,49,0,0,608,480,null);
            case 7 -> g.drawImage(trim,-30,-58,32,58,366,4,498,240,null);
            case 8 -> g.drawImage(atlas,-36,-58,36,58,720,0,1012,480,null);
            case 9 -> {
                shine(g,disc(48),accent);
                paint(g,disc(45),light.shadow);
                for(int k=0;k<32;k++) {
                    g.setColor(new Color(accent));
                    segment(g,k%4==0?2:1,0,40,0,k%4==0?33:36);
                    g.rotate(PI/16);
                }
                g.rotate(.55);
                shape(g,accent,0,-32,11,24,0,13,-11,24);
                shape(g,0xfffae5,0,-32,0,13,-11,24);
            }
            case 10 -> {
                shine(g,new RoundRectangle2D.Double(-54,-35,108,70,12,12),accent);
                paint(g,new RoundRectangle2D.Double(-51,-32,102,64,9,9),light.shadow);
                g.translate(-22,0);
                shine(g,disc(21),accent);
                paint(g,disc(17),0x201d19);
                g.setColor(new Color(accent));
                for(int y=-16;y<=16;y+=8) segment(g,2,12,y,60,y);
            }
            case 11 -> {
                for(int k=0;k<9;k++) {
                    var s=new RoundRectangle2D.Double((k%3-1)*30-12,(k/3-1)*30-12,24,24,9,9);
                    shine(g,s,accent);
                }
            }
        }
        g.dispose();
    }
    BufferedImage details(BufferedImage scene, BufferedImage trim) {
        BufferedImage hi=new BufferedImage(W*2,H*2,BufferedImage.TYPE_INT_ARGB);
        Graphics2D g=graphics(hi);
        g.scale(2,2);
        record(g,scene);
        cabin(g);
        for(int i=0;i<12;i++) miniature(g,scene,trim,hi,i);
        for(int i=0;i<2;i++) {
            Graphics2D note=tile(g,736,272+i*64,64,64);
            note.translate(32,32);
            note.setColor(new Color(i==0 ? 0xeeeae2 : light.metal));
            segment(note,2,-7,8,-7,-10,12,-14,12,4);
            segment(note,2,-7,-5,12,-9);
            note.fillOval(-15,5,10,8);
            note.fillOval(4,1,10,8);
            note.dispose();
        }
        g.dispose();
        return reduce(hi);
    }

    static BufferedImage reduce(BufferedImage hi) {
        BufferedImage result=new BufferedImage(W,H,BufferedImage.TYPE_INT_ARGB);
        Graphics2D g=graphics(result);
        g.drawImage(hi,0,0,W,H,null);
        g.dispose();
        return result;
    }

    BufferedImage instruments(BufferedImage scene) {
        BufferedImage hi=new BufferedImage(W*2,H*2,BufferedImage.TYPE_INT_ARGB);
        clock(hi);
        Graphics2D g=graphics(hi);
        g.scale(2,2);
        phone(g,scene);
        Graphics2D wing=(Graphics2D)g.create();
        wing.translate(656,32);
        wings(wing,light.metal);
        wing.dispose();
        for (int i : new int[]{0,1,2,3,4,5,12}) {
            for(int n=0;n<(i<6 ? 2 : 1);n++) {
                Graphics2D icon=(Graphics2D)g.create();
                if(i<6) icon.translate(i*64+32,304+n*64);
                else icon.translate(512,304);
                icon.setColor(new Color(i<6 && n==0 ? 0xeeeae2 : light.metal));
                symbol(icon,i);
                icon.dispose();
            }
        }
        g.dispose();
        // The badge ends at x=700 and the last dock row at y=400.
        return reduce(hi).getSubimage(0,0,700,400);
    }

    static void caption(Graphics2D g, String s, int x, int y, int size, int ink, boolean book) {
        g.setFont(new Font(book ? Font.SERIF : Font.SANS_SERIF,Font.PLAIN,size));
        g.setColor(new Color(ink));
        g.drawString(s,x-g.getFontMetrics().stringWidth(s)/2,y);
    }

    // Early Linux has a single RGB565 framebuffer and no Android Canvas.
    // Keep every hit area on the same six columns as Home.
    BufferedImage arrival(BufferedImage scene, boolean carplay) {
        var frame=new BufferedImage(W,H,BufferedImage.TYPE_INT_RGB);
        var g=graphics(frame);
        g.drawImage(scene,0,0,null);
        int gold=light.metal, paper=0xfffbee;
        g.setPaint(new GradientPaint(220,0,new Color(light.shadow),574,0,new Color(light.shadow,true)));
        g.fillRect(0,0,W,DOCK);
        var badge=(Graphics2D)g.create();
        badge.translate(74,71);
        wings(badge,gold);
        badge.dispose();
        caption(g,"G E N E S I S",208,79,22,paper,false);
        g.setColor(new Color(gold));
        segment(g,1,40,116,96,116);
        g.fillOval(104,114,5,5);
        g.setFont(new Font(Font.SERIF,Font.PLAIN,42));
        g.setColor(new Color(paper));
        g.drawString("Welcome",37,185);
        g.setFont(new Font(Font.SANS_SERIF,Font.PLAIN,20));
        g.setColor(new Color(gold));
        g.drawString(light.name,40,222);
        caption(g,"Choose an opening screen",400,359,23,paper,false);
        String[] labels={"Home","Map","Radio",carplay ? "CarPlay" : "Media","Climate","Menu"};
        for(int i=0;i<6;i++) {
            int x=(2*i+1)*W/12;
            var icon=(Graphics2D)g.create();
            icon.translate(x,421);
            icon.setColor(new Color(gold));
            if(i==3 && !carplay) {
                segment(icon,2,-7,8,-7,-10,12,-14,12,4);
                segment(icon,2,-7,-5,12,-9);
                icon.fillOval(-15,5,10,8);
                icon.fillOval(4,1,10,8);
            } else symbol(icon,i);
            icon.dispose();
            caption(g,labels[i],x,466,20,paper,false);
        }
        g.dispose();
        return frame;
    }

    // Backdrop only. The system draws and controls the complete notice.
    BufferedImage notice(BufferedImage scene) {
        var frame=new BufferedImage(W,H,BufferedImage.TYPE_INT_RGB);
        var g=graphics(frame);
        int gold=light.metal;
        g.drawImage(scene,0,0,W,244,0,44,W,343,null);
        g.setPaint(new GradientPaint(0,36,new Color(light.shadow,true),0,154,new Color(light.shadow)));
        g.fillRect(0,0,W,H);
        g.setPaint(new GradientPaint(0,242,new Color(0,true),0,H,new Color(0x64000000,true)));
        g.fillRect(0,242,W,H-242);
        var badge=(Graphics2D)g.create();
        badge.translate(79,56);
        wings(badge,gold);
        badge.dispose();
        caption(g,"G E N E S I S",209,64,22,0xfffbee,false);
        g.setColor(new Color(gold));
        segment(g,1,38,137,762,137);
        g.drawOval(39,92,28,28);
        caption(g,"i",54,114,22,gold,true);
        caption(g,"Before you drive",196,116,27,0xfffbee,true);
        // Only the outlines sit beside the two original buttons.
        for(int i=0;i<2;i++) g.drawRoundRect(6+396*i,420,391,50,20,20);
        g.dispose();
        return frame;
    }

    // Match the 4x4 ordered dither of the guest's RGB_565 bitmap conversion.
    // Only the opaque Android landscape gets this treatment. The two Linux
    // frames keep their original colors and the instruments retain alpha.
    static final int[] DITHER={0,4,1,5, 6,2,7,3, 1,5,0,4, 7,3,6,2};
    static short panelColor(int rgb, int x, int y) {
        int d=DITHER[(y&3)*4+(x&3)];
        int r=rgb>>16&255, g=rgb>>8&255, b=rgb&255;
        r=(r+d-(r>>5))>>3;
        g=(g+(d>>1)-(g>>6))>>2;
        b=(b+d-(b>>5))>>3;
        return (short)((r<<11)|(g<<5)|b);
    }

    // Native Android RGBA_8888 pixels have premultiplied color channels.
    static int rgba(int p) {
        int a=p>>>24;
        int r=((p>>16&255)*a+127)/255;
        int g=((p>>8&255)*a+127)/255;
        int b=((p&255)*a+127)/255;
        return (a<<24)|(b<<16)|(g<<8)|r;
    }

    enum Format { RGBA, LANDSCAPE, EARLY }
    static void pixels(Path path, BufferedImage img, Format format) throws Exception {
        int width=img.getWidth(), height=img.getHeight();
        var data=java.nio.ByteBuffer.allocate(width*height*(format==Format.RGBA ? 4 : 2))
            .order(java.nio.ByteOrder.LITTLE_ENDIAN);
        for(int y=0;y<height;y++) for(int x=0;x<width;x++) {
            int p=img.getRGB(x,y);
            if(format==Format.RGBA) data.putInt(rgba(p));
            else if(format==Format.LANDSCAPE) data.putShort(panelColor(p,x,y));
            else data.putShort((short)((p>>8&0xf800)|(p>>5&0x7e0)|(p>>3&31)));
        }
        java.nio.file.Files.write(path,data.array());
    }

    static void clockDigits(Path out) throws Exception {
        var glyphs=new BufferedImage(22*14,36,BufferedImage.TYPE_INT_ARGB);
        var g=graphics(glyphs);
        for(int i=0;i<14;i++)
            caption(g,"0123456789:APM".substring(i,i+1),11+i*22,28,i<11 ? 30 : 21,0xffffff,false);
        g.dispose();
        byte[] alpha=new byte[22*14*36];
        for(int y=0;y<36;y++) for(int x=0;x<22*14;x++)
            alpha[y*22*14+x]=(byte)(glyphs.getRGB(x,y)>>>24);
        java.nio.file.Files.write(out.resolve("Clock.alpha"),alpha);
    }

    public static void main(String[] args) throws Exception {
        Path out=Path.of(args[0]);
        clockDigits(out);
        BufferedImage gallery=new BufferedImage(720,132,BufferedImage.TYPE_INT_RGB);
        Graphics2D g=graphics(gallery);
        for(int index=0;index<LIGHTS.length;index++) {
            var scene=new Scenery(index);
            var image=scene.landscape();
            var trim=scene.instruments(image);
            ImageIO.write(trim,"png",out.resolve(scene.light.name+"Trim.png").toFile());
            var cabin=scene.details(image,trim);
            String name=scene.light.name;
            ImageIO.write(cabin,"png",out.resolve(name+"Cabin.png").toFile());
            pixels(out.resolve(name+".565"),image,Format.LANDSCAPE);
            pixels(out.resolve(name+"Trim.rgba"),trim,Format.RGBA);
            pixels(out.resolve(name+"Cabin.rgba"),cabin,Format.RGBA);
            pixels(out.resolve(name+"Media.565"),scene.arrival(image,false),Format.EARLY);
            pixels(out.resolve(name+"CarPlay.565"),scene.arrival(image,true),Format.EARLY);
            pixels(out.resolve(name+"Notice.565"),scene.notice(image),Format.EARLY);
            g.drawImage(image,index*240,0,(index+1)*240,132,80,0,W,DOCK,null);
        }
        g.dispose();
        ImageIO.write(gallery,"png",out.resolve("Gallery.png").toFile());
    }
}
