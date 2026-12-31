#pragma once

namespace LandscapeCache {
    // The input controller supplies a pose and an asymmetric frustum (including
    // the HUD offset). Build the world projection here, before BtS allocates
    // any per-copy cameras or visits the scene's spatial index.
    struct MapCamera {
        float eye[3],target[3],matrix[16];

        static bool compatible(const BYTE* image) {
            // The world dispatcher reads the position, look-at point, local
            // rotation and lens. Check the original copy and lens setter too.
            return matchesCode(image,0x45cd1e,"\x8b\x46\x08\x89\x4c\x24\x64\x8d\x88\x88\x00\x00\x00") &&
                matchesCode(image,0x45cd3b,"\x05\x7c\x01\x00\x00\x89\x54\x24\x50\x8b\x10") &&
                matchesCode(image,0x45d02f,"\x8b\x46\x08\x83\xc0\x54\x8b\xc8\x8b\x19\x8b\x51\x04") &&
                matchesCode(image,0x45d076,"\x8b\x56\x08\x57\x52\x56\xe8\x5f\xdf\xff\xff") &&
                matchesCode(image,0x45afe0,"\x6a\xff\x68\x93\x7e\xa2\x00\x64\xa1\x00\x00\x00\x00") &&
                matchesCode(image,0x45b0ef,"\x8b\x6c\x24\x28\x8d\x04\x8a\x8d\x45\x54\x8b\x10\x8d\x4b\x54\x89\x11\x8b\x50\x04\x89\x51\x04\x8b\x40\x08\x89\x41\x08") &&
                matchesCode(image,0x45b10c,"\x8d\x75\x30\x8d\x7b\x30\xb9\x09\x00\x00\x00\xf3\xa5\x8d\x8d\xec\x00\x00\x00\x51\x8b\xcb\xe8\xc9\xf5\x49\x00") &&
                matchesCode(image,0x8fa6f0,"\x8b\x54\x24\x04\xd9\x42\x10\xd9\x91\xfc\x00\x00\x00\xd9\x42\x14\xd8\xb1\x0c\x01\x00\x00") &&
                matchesCode(image,0x8fa73e,"\x8b\x02\x89\x81\xec\x00\x00\x00\x8b\x42\x04\x89\x81\xf0\x00\x00\x00\x8b\x42\x08\x89\x81\xf4\x00\x00\x00\x8b\x42\x0c\x89\x81\xf8\x00\x00\x00\x8b\x42\x14\x89\x81\x00\x01\x00\x00\x8a\x52\x18\x88\x91\x04\x01\x00\x00\xc2\x04\x00") &&
                matchesCode(image,0x8fae49,"\x8b\x51\x64\x89\x44\x24\x2c\xd9\x44\x24\x2c\x8b\x41\x70\x89\x54\x24\x3c\x8b\x51\x7c") &&
                matchesCode(image,0x8fae7a,"\x8b\x51\x68\x89\x44\x24\x20\x8b\x41\x74\x89\x54\x24\x30\x8b\x91\x80\x00\x00\x00") &&
                matchesCode(image,0x8faeaa,"\x8b\x51\x6c\x89\x44\x24\x44\x8b\x41\x78\x89\x54\x24\x48\x8b\x91\x84\x00\x00\x00");
        }

        bool read(const BYTE* camera) {
            const float* axes=reinterpret_cast<const float*>(camera+0x30);
            const float* lens=reinterpret_cast<const float*>(camera+0xec);
            const float dx=lens[1]-lens[0],dy=lens[2]-lens[3];
            const float nearZ=lens[4],farZ=lens[5];
            if (camera[0x104] || !(dx>0 && dy>0 && nearZ>0 && farZ>nearZ)) return false;
            memcpy(eye,camera+0x54,sizeof(eye));
            memcpy(target,camera+0x17c,sizeof(target));
            const float ratio=farZ/(farZ-nearZ);
            for (int i=0;i<3;++i) {
                const float* row=axes+3*i;
                matrix[i]=(2*row[2]-(lens[0]+lens[1])*row[0])/dx;
                matrix[i+4]=(2*row[1]-(lens[2]+lens[3])*row[0])/dy;
                matrix[i+8]=ratio*row[0];
                matrix[i+12]=row[0];
            }
            matrix[11]=-ratio*nearZ;
            return true;
        }
        void translate(float* clip,float x,float y) const {
            for (int i=0;i<16;i+=4) {
                const float* r=matrix+i;
                memcpy(clip+i,r,3*sizeof(float));
                clip[i+3]=(i==8 ? matrix[11] : 0.f)-
                    (r[0]*(eye[0]+x)+r[1]*(eye[1]+y)+r[2]*eye[2]);
            }
        }
    };

    static void drawLayers(Device& d,const float* clip,bool overview);
    static void drawMap(Device& d,const BYTE* input) {
        MapCamera camera;
        if (!camera.read(input)) return;
        const float w=d.ground.w*plotSize,h=d.ground.h*plotSize;
        if (!(w>0 && h>0)) return;
        const bool wx=(d.surface.wrap&1)!=0,wy=(d.surface.wrap&2)!=0;
        const float x=wx ? -roundf(camera.target[0]/w)*w : 0;
        const float y=wy ? -roundf(camera.target[1]/h)*h : 0;
        float clip[16];
        // GroundGrid rejects whole copies before collecting patches. Draw
        // the central copy last so AMR and markers share its projection.
        for (int j=-int(wy);j<=int(wy);++j) for (int i=-int(wx);i<=int(wx);++i) {
            if (!i && !j) continue;
            camera.translate(clip,x+i*w,y+j*h);
            drawLayers(d,clip,false);
        }
        camera.translate(clip,x,y);
        drawLayers(d,clip,false);
        if (MapMarkers::overlay) MapMarkers::overlay->draw(d,camera.target,nullptr);
    }
}
