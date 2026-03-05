import warnings
import numpy as np
from scipy.optimize import curve_fit
from scipy.special import erf
from scipy.interpolate import CubicSpline

# https://stackoverflow.com/questions/34235530/how-to-get-high-and-low-envelope-of-a-signal
def hl_envelopes_idx(s, dmin=1, dmax=1, split=False):
    """
    Input :
    s: 1d-array, data signal from which to extract high and low envelopes
    dmin, dmax: int, optional, size of chunks, use this if the size of the input signal is too big
    split: bool, optional, if True, split the signal in half along its mean, might help to generate the envelope in some cases
    Output :
    lmin,lmax : high/low envelope idx of input signal s
    """

    # locals min      
    lmin = (np.diff(np.sign(np.diff(s))) > 0).nonzero()[0] + 1 
    # locals max
    lmax = (np.diff(np.sign(np.diff(s))) < 0).nonzero()[0] + 1 
    
    if split:
        # s_mid is zero if s centered around x-axis or more generally mean of signal
        s_mid = np.mean(s) 
        # pre-sorting of locals min based on relative position with respect to s_mid 
        lmin = lmin[s[lmin]<s_mid]
        # pre-sorting of local max based on relative position with respect to s_mid 
        lmax = lmax[s[lmax]>s_mid]

    # global min of dmin-chunks of locals min 
    lmin = lmin[[i+np.argmin(s[lmin[i:i+dmin]]) for i in range(0,len(lmin),dmin)]]
    # global max of dmax-chunks of locals max 
    lmax = lmax[[i+np.argmax(s[lmax[i:i+dmax]]) for i in range(0,len(lmax),dmax)]]
    
    return lmin,lmax

# https://stackoverflow.com/questions/14605734/numpy-split-1d-array-of-chunks-separated-by-nans-into-a-list-of-the-chunks
def split_nan(a):
    return [a[s] for s in np.ma.clump_unmasked(np.ma.masked_invalid(a))]


class fitFunc:

    def __init__(self,fitName,parNames):
        self.fitName = fitName
        self.parNames = parNames
        self.parameterIndices = self.maskGuess(list(range(len(parNames))))
        self.transformedIndices = [] # this is used to color transformedParameters in fitTableWidget so signify that they do not affect the fit
        for i in range(len(parNames)):
            if i not in self.parameterIndices:
                self.transformedIndices.append(i)

    def fitFunction(self,xdata,*args):
        raise NotImplementedError()

    def maskGuess(self,guess):
        raise NotImplementedError()

    def transformPar(self,fitPar,x,y):
        raise NotImplementedError()
    
    def createGuess(self,*,guess,xdata,ydata,autoGuess):
        raise NotImplementedError()
    
    def makeBounds(self,xdata,ydata):
        raise NotImplementedError()
    
    def fit(self,x,y,guess):
        raise NotImplementedError()
    
    def eval(self,par,x):
        raise NotImplementedError()


class gaussFit(fitFunc):
    def __init__(self):
        name = 'Gaussian'
        parNames = ['Amp (V)','Area (V⋅ms)','σ (ms)','Temp (μK)','μ (ms)','offset (V)']
        super().__init__(name,parNames)

    def σToTemp(self,σ):
        # old code pulled from QuIC B
        # I don't know what all the variables stand for
        ph = 0
        dt = 118

        dt = dt*1e-03
        ph = ph*1e-3

        m = 2.206948e-25 #mass in Kg#
        KB = 1.380658e-23 #Boltzmann constant in mKs#
        g = 9.7902 #grav acc in Tucson in mKs#

        a = (ph/(g*dt*σ))**2 / 12
        a = 0.5 + np.sqrt(0.25-a)

        return 1e6*   ((σ/1000)**2)  *  (g**2)  /(KB)*m*(a**2)
    
    def fitFunction(self,xdata,amp,σ,μ,offset):
        # *args allows other variables to be passed as part of the fit that don't affect the 
        return amp * np.exp( -.5 * ((xdata-μ)/σ)**2  ) + offset

    def maskGuess(self, guess):
        if guess is None:
            return None
        else:
            Amplitude,Area,σ,Temp,μ,offset = guess
            # guess is of form (area,σ,temp,μ,offset)
            return [Amplitude,σ,μ,offset]
    
    def transformPar(self, fitPar,x,y):
        # fitPar of form (area,σ,μ,offset)
        if fitPar is None:
            return [None]*6
        Amplitude,σ,μ,offset = fitPar
        Area = Amplitude*np.sqrt(2*np.pi)*σ
        c = 1/(np.sqrt(2)*σ)
        # Area = Amplitude*np.sqrt(2*np.pi)*σ*(erf((x.max()-μ)*c) - erf((x.min()-μ)*c))/2
        Temp = self.σToTemp(σ)
        return [Amplitude,Area,σ,Temp,μ,offset]
        
    def createGuess(self, *, guess, xdata, ydata, autoGuess):
        imax = ydata.argmax()
        imin = ydata.argmin()
        # area = np.trapz(ydata-ydata[imin],xdata)
        # amp = ydata[imax]-ydata[imin]
        
        μ = xdata[imax]
        # halfMax = (ydata[imax]+ydata[imin])/2
        # key = np.where(ydata>halfMax)
        # if len(key[0]) < 2:
        #     σ = np.ptp(xdata)
        # else:
        #     σ = np.ptp(xdata[key])/(2*np.sqrt(2*np.log(2)))
        σ = 1
        guess = self.fitFunction(xdata,1,σ,μ,0)
        amp,offset = (np.linalg.pinv(np.vstack((guess,np.ones_like(guess))).T) @ ydata.T).ravel()
        area = amp*np.sqrt(2*np.pi)*σ
        offset = ydata[imin]
        return amp,area,σ,self.σToTemp(σ),μ,offset # 0 represents a dummy guess
        
    def makeBounds(self,xdata,ydata):
        ymax = np.abs(ydata).max()
        # print(np.array([-2*ymax,0,xdata[0],-2*ymax]),np.array([2*ymax,10,xdata[-1],2*ymax])  )
        return (np.array([-2*ymax,0,xdata[0],-2*ymax]),np.array([2*ymax,10,xdata[-1],2*ymax])  )

    def fit(self, x, y, guess):
        xfit,yfit = x.copy(),y.copy()
        if (len(xfit)>1000):
            xfit = xfit[::100]
            yfit = yfit[::100]
        guess = self.maskGuess(guess)
        key = np.where(np.logical_not(np.isnan(yfit)))
        if len(xfit[key]) < 5:
            return None # do nothing until a reasonable amount of fit has been stored
        try:
            bounds = self.makeBounds(xfit,yfit)
            popt, pcov = curve_fit(self.fitFunction,xfit[key],yfit[key],p0=guess,bounds=bounds)
        except RuntimeError:

            warnings.warn("Runtime error occurred during fit")
            popt = None

        popt = self.transformPar(popt,xfit[key],yfit[key])
        
        return popt
    
    def eval(self, par, x):
        if par is None:
            return np.zeros_like(x)*np.NaN
        par = self.maskGuess(par)
        for p in par:
            if p is None:
                return np.zeros_like(x)*np.NaN
        return x,self.fitFunction(x,*par)
    

class polarimetryFit(fitFunc):
    def __init__(self):
        name = 'Polarimetry'
        parNames = ['Amp (V)','Decay (ms)','X (ms)', 'Y (ms)', 'x3', 'x2', 'x1','x0']
        super().__init__(name,parNames)

    def fitFunction(self, xdata,Amp,tau,X,Y,x1,x2,x3):
        xdata,xmax,xmin = split_nan(xdata) # xdata has (normal_data,nan,transformed_data)
        xfit = xmax - X
        return Amp*np.exp(-xfit/tau) + Y + x1*xfit + (x2/2)*xfit**2 + (x3/6)*xfit**3

    def maskGuess(self, guess):
        return guess[:4] # only return components relevant to decay
    
    def transformPar(self, fitPar, x, y):
        return fitPar
    
    def transformData(self,xdata,ydata):
        lmin,lmax = hl_envelopes_idx(ydata,dmin=15,dmax=15)
        xtransform = np.concatenate((xdata,[np.nan],xdata[lmax],[np.nan],xdata[lmin]))
        ytransform = np.concatenate((ydata,[np.nan],ydata[lmax],[np.nan],ydata[lmin]))
        return xtransform,ytransform


    def createGuess(self, *, guess, xdata, ydata, autoGuess):
        key = np.where(np.logical_not(np.isnan(ydata)))
        xtransform,ytransform = self.transformData(xdata[key],ydata[key])
        x,xfit,xlow = split_nan(xtransform)
        y,yhigh,ylow = split_nan(ytransform)

        ylow_interp = np.interp(xfit,xlow,ylow)
        y_mean = (yhigh+ylow_interp)/2
        y_diff = (yhigh-ylow_interp)/2

        # amp,tau,x,y
        x0 = xfit[0]
        y0 = y_diff[-1]
        amp0 = y_diff[0]
        tau0 = xfit[y_diff>amp0/2][-1]-x0
        return np.array([amp0,tau0,x0,y0,0,0,0,0])

    def makeBounds(self, xdata, ydata):
        # amp,tau,x,y
        return (np.array([0,0,-np.inf,-np.inf]),np.array([np.inf,np.inf,np.inf,np.inf]))
    
    def decay_fit(self,xdata,amp,tau,offx,offy):
        return amp*np.exp(-(xdata-offx)/tau) + offy

    def fit(self, x, y, guess):
        key = np.where(np.logical_not(np.isnan(y)))
        xtransform,ytransform = self.transformData(x[key],y[key])
        x,xfit,xlow = split_nan(xtransform)
        y,yhigh,ylow = split_nan(ytransform)

        ylow_interp = np.interp(xfit,xlow,ylow)
        y_mean = (yhigh+ylow_interp)/2
        y_diff = (yhigh-ylow_interp)/2

        try:
            guess = self.maskGuess(guess)
            bounds = self.makeBounds(xfit,y_diff)
            p = np.polyfit(xfit,y_mean,deg=3)
            
            popt, pcov = curve_fit(self.decay_fit,xfit,y_diff,p0=guess,bounds=bounds)
            
        except RuntimeError:
            warnings.warn("Runtime error occurred during fit")
            popt = None
        
        popt = self.transformPar(popt,xfit,y_diff)
        
        return np.concatenate((popt,p))
    
    def eval(self, par, x):
        decay_par = par[:4]
        mean_par = par[4:]
        y_mean = np.polyval(mean_par,x)
        y_delta = self.decay_fit(x,*decay_par)
        x_eval = np.concatenate((x,[np.nan],x,[np.nan],x))
        y_eval = np.concatenate((y_mean+y_delta,[np.nan],y_mean,[np.nan],y_mean-y_delta))
        return x_eval,y_eval

# class gaussFit(fitFunc):

#     def maskGuess(self,guess):
#         # mask function allows arrays with dependent parameters like standard deviation and tempurature
#         if guess is None:
#             return None
#         else:
            
#             if self.maskFunction is None:
#                 return np.array(guess)
#             else:
#                 return np.array(self.maskFunction(guess))
        
#     def transformPar(self,fitParams):
#         if self.transformFunction is None:
#             return fitParams
#         else:
#             return self.transformFunction(fitParams)

#     def createGuess(self,*,guess,xdata,ydata,autoGuess):
#         if self.transformDataFunction is not None:
#             xfit,yfit = self.transformDataFunction(xdata,ydata)
#         else:
#             xfit,yfit = xdata.copy(),ydata.copy()
#         if autoGuess or (guess is None):
#             if self.guessFunction is None:
#                 return None
#             else:
#                 return self.guessFunction(xfit,yfit)
#         else:
#             return guess # manually set guess for initial fit parameters
        
#         # return self.guessFunction(xdata,ydata)

#     def fit(self,x,y,guess):
#         if self.transformDataFunction is not None:
#             xfit,yfit = self.transformDataFunction(x,y)
#         else:
#             xfit,yfit = x.copy(),y.copy()
#         if (len(xfit)>1000) and (self.fitName=='Gaussian'):
#             xfit = xfit[::100]
#             yfit = yfit[::100]
#         guess = self.maskGuess(guess)
#         key = np.where(np.logical_not(np.isnan(yfit)))
#         if len(xfit[key]) < 5:
#             return None # do nothing until a reasonable amount of fit has been stored
#         try:
#             if self.boundsFunction is None:
#                 popt, pcov = curve_fit(self.fitFunction,xfit[key],yfit[key],p0=guess)
#             else:
#                 print('fit2')
#                 print('xfit')
#                 print(xfit[key])
#                 print('yfit')
#                 print(yfit[key])
#                 print('guess')
#                 print(guess)
#                 # print(guess)
#                 bounds = self.boundsFunction(xfit,yfit)
#                 # print(bounds[0])
#                 # print(bounds[1])
#                 print('bounds')
#                 print(bounds)

#                 np.savez('testfit.npz',xfit=xfit[key],yfit=yfit[key],p0=guess,bounds=bounds)

#                 popt, pcov = curve_fit(self.fitFunction,xfit[key],yfit[key],p0=guess,bounds=bounds)
#                 print(popt)
#                 N = len(xfit[key])
#                 # σ = np.std(yfit[])
#                 poly = np.polyfit(xfit[key],yfit[key],deg=1)
#         except RuntimeError:
#             print('exception')
#             warnings.warn("Runtime error occurred during fit")
#             popt = None
#         if self.transformFunction is not None:
#             popt = self.transformFunction(popt, xfit[key],yfit[key])
        
#         return popt

#     def eval(self,par,x):
#         if par is None:
#             return np.zeros_like(x)*np.NaN
#         if self.maskFunction is not None:
#             par = self.maskFunction(par)
#         for p in par:
#             if p is None:
#                 return np.zeros_like(x)*np.NaN
#         return self.fitFunction(x,*par)
    

# def σToTemp(σ):
#     # old code pulled from QuIC B
#     # I don't know what all the variables stand for
#     ph = 0
#     dt = 118

#     dt = dt*1e-03
#     ph = ph*1e-3

#     m = 2.206948e-25 #mass in Kg#
#     KB = 1.380658e-23 #Boltzmann constant in mKs#
#     g = 9.7902 #grav acc in Tucson in mKs#

#     a = (ph/(g*dt*σ))**2 / 12
#     a = 0.5 + np.sqrt(0.25-a)

#     return 1e6*   ((σ/1000)**2)  *  (g**2)  /(KB)*m*(a**2)

# def gaussFitFunction(xdata,amp,σ,μ,offset):
#     # *args allows other variables to be passed as part of the fit that don't affect the 
#     return amp * np.exp( -.5 * ((xdata-μ)/σ)**2  ) + offset

# def gaussGuessFunction(xdata,ydata):
#     imax = ydata.argmax()
#     imin = ydata.argmin()
#     # area = np.trapz(ydata-ydata[imin],xdata)
#     # amp = ydata[imax]-ydata[imin]
    
#     μ = xdata[imax]
#     # halfMax = (ydata[imax]+ydata[imin])/2
#     # key = np.where(ydata>halfMax)
#     # if len(key[0]) < 2:
#     #     σ = np.ptp(xdata)
#     # else:
#     #     σ = np.ptp(xdata[key])/(2*np.sqrt(2*np.log(2)))
#     σ = 1
#     guess = gaussFitFunction(xdata,1,σ,μ,0)
#     amp,offset = (np.linalg.pinv(np.vstack((guess,np.ones_like(guess))).T) @ ydata.T).ravel()
    
#     area = amp*np.sqrt(2*np.pi)*σ
    
#     offset = ydata[imin]

#     print(amp,area,σ,σToTemp(σ),μ,offset)

#     return amp,area,σ,σToTemp(σ),μ,offset # 0 represents a dummy guess

# def gaussBoundsFunction(xdata,ydata):
#     ymax = np.abs(ydata).max()
#     print(np.array([-2*ymax,0,xdata[0],-2*ymax]),np.array([2*ymax,10,xdata[-1],2*ymax])  )
#     return (np.array([-2*ymax,0,xdata[0],-2*ymax]),np.array([2*ymax,10,xdata[-1],2*ymax])  )

# def gaussMaskFunction(guess):
#     Amplitude,Area,σ,Temp,μ,offset = guess
#     # guess is of form (area,σ,temp,μ,offset)
#     return [Amplitude,σ,μ,offset]

# def gaussTransformFunction(fitPar,x,y):
#     # fitPar of form (area,σ,μ,offset)
#     if fitPar is None:
#         return [None]*6
#     Amplitude,σ,μ,offset = fitPar
#     Area = Amplitude*np.sqrt(2*np.pi)*σ
#     c = 1/(np.sqrt(2)*σ)
#     # Area = Amplitude*np.sqrt(2*np.pi)*σ*(erf((x.max()-μ)*c) - erf((x.min()-μ)*c))/2
#     Temp = σToTemp(σ)
#     return [Amplitude,Area,σ,Temp,μ,offset]





# def polarimetryDataTransform(xdata,ydata):
    

# def polarimetryFitFunction(xdata,Amp,tau,X,Y,x1,x2,x3):
#     xdata,xmax,xmin = split_nan(xdata) # xdata has (normal_data,nan,transformed_data)
    
#     xfit = xmax - X
#     return Amp*np.exp(-xfit/tau) + Y + x1*xfit + (x2/2)*xfit**2 + (x3/6)*xfit**3

# def polarimetryGuessFunction(xdata,ydata):
#     # amp, decay, X,Y,x1,x2,x3
#     xdata,xmax,xmin = split_nan(xdata)
#     ydata,ymax,ymin = split_nan(ydata)

#     spline = CubicSpline(xmin,ymin)
#     ymin_interp = spline(xmax)

#     ymean = ymax

#     amp = np.ptp(ymax)
#     decay = np.ptp(xmax[ymax>ymax.max()-amp/2])
#     X = xmax[0]
#     Y = ymax.min()

#     yc = np.convolve(ymax,np.ones(10),mode='valid') # output starts at xmax[5]
#     xc = xmax[4:-5]
#     x3,x2,x1,Y = np.polyfit(xc,yc,deg=3)
#     x3 *= 6
#     x2 *= 2
#     return np.array([amp,decay,X,Y,x1,x2,x3])

# def polarimetryBoundsFunction(xdata,ydata):
#     # amp, decay, X,Y,x1,x2,x3
#     low = np.array([0,0,0,-np.inf,-np.inf,-np.inf,-np.inf])
#     hi = np.array([np.inf]*7)
#     return (low,hi )

# def polarimetryMaskFunction(guess):
#     return guess

# def polarimetryTransformFunction(fitPar,x,y):
#     return fitPar

gaussFitObject = gaussFit()
polarimetryFitObject = polarimetryFit()