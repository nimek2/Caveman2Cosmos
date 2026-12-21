#pragma once
#include "WorldTurnRpc.h"
inline CvWString worldTurnText(CvWString tag){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag);}
 } call;call.tag=&tag;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0>
inline CvWString worldTurnText(CvWString tag,const A0& a0){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3,class A4>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3,a4);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  const A4* a4;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3,*a4);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.a4=&a4;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3,class A4,class A5>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3,a4,a5);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  const A4* a4;
  const A5* a5;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3,*a4,*a5);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.a4=&a4;
 call.a5=&a5;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3,a4,a5,a6);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  const A4* a4;
  const A5* a5;
  const A6* a6;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3,*a4,*a5,*a6);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.a4=&a4;
 call.a5=&a5;
 call.a6=&a6;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3,a4,a5,a6,a7);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  const A4* a4;
  const A5* a5;
  const A6* a6;
  const A7* a7;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3,*a4,*a5,*a6,*a7);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.a4=&a4;
 call.a5=&a5;
 call.a6=&a6;
 call.a7=&a7;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  const A4* a4;
  const A5* a5;
  const A6* a6;
  const A7* a7;
  const A8* a8;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3,*a4,*a5,*a6,*a7,*a8);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.a4=&a4;
 call.a5=&a5;
 call.a6=&a6;
 call.a7=&a7;
 call.a8=&a8;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  const A4* a4;
  const A5* a5;
  const A6* a6;
  const A7* a7;
  const A8* a8;
  const A9* a9;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3,*a4,*a5,*a6,*a7,*a8,*a9);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.a4=&a4;
 call.a5=&a5;
 call.a6=&a6;
 call.a7=&a7;
 call.a8=&a8;
 call.a9=&a9;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9,class A10>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9,const A10& a10){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  const A4* a4;
  const A5* a5;
  const A6* a6;
  const A7* a7;
  const A8* a8;
  const A9* a9;
  const A10* a10;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3,*a4,*a5,*a6,*a7,*a8,*a9,*a10);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.a4=&a4;
 call.a5=&a5;
 call.a6=&a6;
 call.a7=&a7;
 call.a8=&a8;
 call.a9=&a9;
 call.a10=&a10;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9,class A10,class A11>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9,const A10& a10,const A11& a11){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  const A4* a4;
  const A5* a5;
  const A6* a6;
  const A7* a7;
  const A8* a8;
  const A9* a9;
  const A10* a10;
  const A11* a11;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3,*a4,*a5,*a6,*a7,*a8,*a9,*a10,*a11);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.a4=&a4;
 call.a5=&a5;
 call.a6=&a6;
 call.a7=&a7;
 call.a8=&a8;
 call.a9=&a9;
 call.a10=&a10;
 call.a11=&a11;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9,class A10,class A11,class A12>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9,const A10& a10,const A11& a11,const A12& a12){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11,a12);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  const A4* a4;
  const A5* a5;
  const A6* a6;
  const A7* a7;
  const A8* a8;
  const A9* a9;
  const A10* a10;
  const A11* a11;
  const A12* a12;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3,*a4,*a5,*a6,*a7,*a8,*a9,*a10,*a11,*a12);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.a4=&a4;
 call.a5=&a5;
 call.a6=&a6;
 call.a7=&a7;
 call.a8=&a8;
 call.a9=&a9;
 call.a10=&a10;
 call.a11=&a11;
 call.a12=&a12;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9,class A10,class A11,class A12,class A13>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9,const A10& a10,const A11& a11,const A12& a12,const A13& a13){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11,a12,a13);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  const A4* a4;
  const A5* a5;
  const A6* a6;
  const A7* a7;
  const A8* a8;
  const A9* a9;
  const A10* a10;
  const A11* a11;
  const A12* a12;
  const A13* a13;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3,*a4,*a5,*a6,*a7,*a8,*a9,*a10,*a11,*a12,*a13);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.a4=&a4;
 call.a5=&a5;
 call.a6=&a6;
 call.a7=&a7;
 call.a8=&a8;
 call.a9=&a9;
 call.a10=&a10;
 call.a11=&a11;
 call.a12=&a12;
 call.a13=&a13;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9,class A10,class A11,class A12,class A13,class A14>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9,const A10& a10,const A11& a11,const A12& a12,const A13& a13,const A14& a14){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11,a12,a13,a14);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  const A4* a4;
  const A5* a5;
  const A6* a6;
  const A7* a7;
  const A8* a8;
  const A9* a9;
  const A10* a10;
  const A11* a11;
  const A12* a12;
  const A13* a13;
  const A14* a14;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3,*a4,*a5,*a6,*a7,*a8,*a9,*a10,*a11,*a12,*a13,*a14);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.a4=&a4;
 call.a5=&a5;
 call.a6=&a6;
 call.a7=&a7;
 call.a8=&a8;
 call.a9=&a9;
 call.a10=&a10;
 call.a11=&a11;
 call.a12=&a12;
 call.a13=&a13;
 call.a14=&a14;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9,class A10,class A11,class A12,class A13,class A14,class A15>
inline CvWString worldTurnText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9,const A10& a10,const A11& a11,const A12& a12,const A13& a13,const A14& a14,const A15& a15){
 if(!WorldTurn::onWorker())return WorldTurn::originalDll()->getTextRaw(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11,a12,a13,a14,a15);
 struct Invoke:WorldTurn::Call {CvWString* tag;CvWString result;
  const A0* a0;
  const A1* a1;
  const A2* a2;
  const A3* a3;
  const A4* a4;
  const A5* a5;
  const A6* a6;
  const A7* a7;
  const A8* a8;
  const A9* a9;
  const A10* a10;
  const A11* a11;
  const A12* a12;
  const A13* a13;
  const A14* a14;
  const A15* a15;
  void execute(){result=WorldTurn::originalDll()->getTextRaw(*tag,*a0,*a1,*a2,*a3,*a4,*a5,*a6,*a7,*a8,*a9,*a10,*a11,*a12,*a13,*a14,*a15);}
 } call;call.tag=&tag;
 call.a0=&a0;
 call.a1=&a1;
 call.a2=&a2;
 call.a3=&a3;
 call.a4=&a4;
 call.a5=&a5;
 call.a6=&a6;
 call.a7=&a7;
 call.a8=&a8;
 call.a9=&a9;
 call.a10=&a10;
 call.a11=&a11;
 call.a12=&a12;
 call.a13=&a13;
 call.a14=&a14;
 call.a15=&a15;
 call.presentationBarrier=false;WorldTurn::dispatch(call,"engine::getText");return call.result;
}
inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag){return worldTurnText(tag);}
template<class A0> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0){return worldTurnText(tag,a0);}
template<class A0,class A1> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1){return worldTurnText(tag,a0,a1);}
template<class A0,class A1,class A2> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2){return worldTurnText(tag,a0,a1,a2);}
template<class A0,class A1,class A2,class A3> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3){return worldTurnText(tag,a0,a1,a2,a3);}
template<class A0,class A1,class A2,class A3,class A4> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4){return worldTurnText(tag,a0,a1,a2,a3,a4);}
template<class A0,class A1,class A2,class A3,class A4,class A5> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5){return worldTurnText(tag,a0,a1,a2,a3,a4,a5);}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6){return worldTurnText(tag,a0,a1,a2,a3,a4,a5,a6);}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7){return worldTurnText(tag,a0,a1,a2,a3,a4,a5,a6,a7);}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8){return worldTurnText(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8);}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9){return worldTurnText(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9);}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9,class A10> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9,const A10& a10){return worldTurnText(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10);}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9,class A10,class A11> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9,const A10& a10,const A11& a11){return worldTurnText(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11);}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9,class A10,class A11,class A12> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9,const A10& a10,const A11& a11,const A12& a12){return worldTurnText(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11,a12);}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9,class A10,class A11,class A12,class A13> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9,const A10& a10,const A11& a11,const A12& a12,const A13& a13){return worldTurnText(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11,a12,a13);}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9,class A10,class A11,class A12,class A13,class A14> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9,const A10& a10,const A11& a11,const A12& a12,const A13& a13,const A14& a14){return worldTurnText(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11,a12,a13,a14);}
template<class A0,class A1,class A2,class A3,class A4,class A5,class A6,class A7,class A8,class A9,class A10,class A11,class A12,class A13,class A14,class A15> inline CvWString CvDLLUtilityIFaceBase::getText(CvWString tag,const A0& a0,const A1& a1,const A2& a2,const A3& a3,const A4& a4,const A5& a5,const A6& a6,const A7& a7,const A8& a8,const A9& a9,const A10& a10,const A11& a11,const A12& a12,const A13& a13,const A14& a14,const A15& a15){return worldTurnText(tag,a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11,a12,a13,a14,a15);}
