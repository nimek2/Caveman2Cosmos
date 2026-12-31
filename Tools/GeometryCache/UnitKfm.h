#pragma once
#include "FastArt.h"
#include <algorithm>
#include <map>
#include <vector>

// The unit pack contains only successfully sampled clips. Keep the original
// event IDs so a missing KF cannot shift the other variants of its action.
struct UnitKfm {
    ArtFiles::Source source={};
    FastArt::Block block;
    std::vector<UINT> events;
    bool loaded=false;
    float asynchronous=.25f;
    std::map<std::pair<UINT,UINT>,float> fades;
    float transition(UINT from,UINT to) const {
        const auto it=fades.find({from,to});
        return it==fades.end() ? asynchronous : it->second;
    }

    // Match the converter's priority, including loose overrides in each root.
    static void locate(std::map<std::string,UnitKfm>& files) {
        if (files.empty()) return;
        const auto assets=[&](const std::wstring& dir) {
            if (dir.empty()) return;
            std::vector<std::wstring> archives;
            ArtFiles::files(dir+L"*.fpk",[&](const WIN32_FIND_DATAW& item) {
                archives.push_back(dir+item.cFileName);
            });
            std::sort(archives.begin(),archives.end(),[](const auto& a,const auto& b) {
                return _wcsicmp(a.c_str(),b.c_str())<0;
            });
            for (const auto& file:archives) {
                ArtFiles::scan(file,[&](const char* name,UINT len,UINT offset,UINT length) {
                    if (_strnicmp(name+len-4,".kfm",4)) return;
                    std::string key(name,len);
                    for (char& c:key) {
                        if (c=='\\') c='/';
                        if (c>='A' && c<='Z') c+='a'-'A';
                    }
                    auto it=files.find(key);
                    if (it!=files.end()) it->second.source={file,offset,length};
                });
            }
            for (auto& pair:files) {
                const auto& key=pair.first;
                const auto file=dir+std::wstring(key.begin(),key.end());
                WIN32_FILE_ATTRIBUTE_DATA info;
                if (GetFileAttributesExW(file.c_str(),GetFileExInfoStandard,&info) &&
                    !info.nFileSizeHigh && info.nFileSizeLow<=65536)
                    pair.second.source={file,0,info.nFileSizeLow};
            }
        };
        const auto game=ArtFiles::folder(nullptr);
        if (!game.empty()) {
            assets(game+L"..\\Assets\\");
            assets(game+L"..\\Warlords\\Assets\\");
            assets(game+L"Assets\\");
        }
        if (HMODULE mod=GetModuleHandleW(L"CvGameCoreDLL.dll")) assets(ArtFiles::folder(mod));
    }

    // Same KFM 1/2 directory as Wildlife.animations. Skip strings and
    // transition chains without loading the underlying KF files or sampling poses.
    bool decode(const std::vector<BYTE>& data,std::vector<UINT>& ids) {
        const auto line=std::find(data.begin(),data.end(),'\n');
        if (line==data.end()) return false;
        std::string header(data.begin(),line);
        if (!header.empty() && header.back()=='\r') header.pop_back();
        const auto version=header.substr(header.rfind(' ')+1);
        const bool modern=version=="2.0.0.0b";
        if (!modern && version!="1.2.4b") return false;
        size_t pos=line-data.begin()+1;
        auto skip=[&](UINT n) {
            if (n>data.size()-pos) return false;
            pos+=n;
            return true;
        };
        auto word=[&](UINT& n) {
            if (!skip(4)) return false;
            memcpy(&n,data.data()+pos-4,4);
            return true;
        };
        auto string=[&]() { UINT n; return word(n) && skip(n); };
        const auto seconds=[&](float& t) {
            if (!skip(4)) return false;
            memcpy(&t,data.data()+pos-4,4);
            return t>=0 && t<=60;
        };
        UINT count;
        float sync;
        if ((modern && !skip(1)) || !string() || !string() || !skip(8) ||
            !seconds(sync) || !seconds(asynchronous) || !word(count)) return false;
        for (UINT i=0;i<count;++i) {
            UINT code,transitions;
            if (!word(code) || (!modern && !string()) || !string() || !skip(4) || !word(transitions)) return false;
            code&=65535;
            if (code>=1000 && code<33000) ids.push_back(code);
            for (UINT j=0;j<transitions;++j) {
                UINT target,type,n;
                if (!word(target) || !word(type)) return false;
                target&=65535;
                float duration=type==4 ? sync : asynchronous;
                if (type!=4 && type!=5 && !seconds(duration)) return false;
                // Only cache transitions to and from rest. The GPU blends
                // sampled poses, never retaining KFM strings or KF tracks.
                if (code==1000 || target==1000) fades[{code,target}]=duration;
                if (type==4 || type==5) continue;
                if (!word(n)) return false;
                for (UINT k=0;k<n;++k) if (!string() || !string()) return false;
                if (!word(n) || n>(data.size()-pos)/8 || !skip(n*8)) return false;
            }
        }
        return true;
    }

    const std::vector<UINT>& read() {
        if (!loaded) {
            loaded=true;
            std::vector<BYTE> data;
            if (block) {
                FastArt::View view;
                if (!view.map(block)) return events;
                data.assign(view.data(),view.data()+view.size());
            } else {
                if (!source.length) return events;
                auto f=ArtFiles::open(source.file);
                data.resize(source.length);
                if (!f || fseek(f.get(),source.offset,SEEK_SET) ||
                    fread(data.data(),1,data.size(),f.get())!=data.size()) return events;
            }
            if (!decode(data,events)) { events.clear(); fades.clear(); asynchronous=.25f; }
        }
        return events;
    }
};
